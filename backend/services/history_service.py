import json
from ..database.connection import get_connection
from ..database.database import coordinate_location_id, upsert_location

def _json_value(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", by_alias=True)
    return value

def save_prediction(inputs, result):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO prediction_history (category, probability, inputs_json) VALUES (?, ?, ?)",
            (result["category"], result["probability"], __import__("json").dumps(inputs)),
        )

def save_api_prediction(inputs: dict, result: dict) -> None:
    location_id = inputs.get("dhm_station") or inputs.get("location")
    if not location_id:
        location_id = coordinate_location_id(inputs["latitude"], inputs["longitude"])
    location_name = inputs.get("location") or str(location_id)
    with get_connection() as connection:
        upsert_location(
            connection, location_id=location_id, name=location_name,
            river=inputs.get("river"), basin=inputs.get("basin"),
            dhm_station=inputs.get("dhm_station"), latitude=inputs.get("latitude"),
            longitude=inputs.get("longitude"), elevation_m=inputs.get("elevation_m"),
        )
        connection.execute(
            """INSERT INTO predictions
            (prediction_id,location_id,created_at,observation_date,flood_probability,risk_level,flood_outcome,model,
             rain_mm,precipitation_mm,temperature_mean_c,relative_humidity_mean_pct,river_discharge_m3s,
             soil_moisture_0_100cm_m3m3,provenance_json,inputs_json,model_version,risk_probabilities_json,consistency_warning)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (result["predictionId"], location_id,
             result["createdAt"].isoformat() if hasattr(result["createdAt"], "isoformat") else result["createdAt"],
             str(inputs.get("date", "")), result["floodProbability"], result["floodRiskLevel"],
             result["floodOutcome"], result["model"], inputs["rain_mm"], inputs["precipitation_mm"],
             inputs["temperature_mean_c"], inputs["relative_humidity_mean_pct"],
             inputs["river_discharge_m3s"], inputs["soil_moisture"],
             json.dumps(_json_value(result["provenance"])), json.dumps({**inputs, "modelFeatures": result.get("inputFeatures")}), result.get("modelVersion"),
             json.dumps(result.get("riskProbabilities")) if result.get("riskProbabilities") is not None else None,
             result.get("consistencyWarning")),
        )
        connection.execute(
            "INSERT INTO api_prediction_records (prediction_id, created_at, location, latitude, longitude, flood_probability, flood_risk_level, flood_outcome, model, provenance_json, inputs_json, model_version, risk_probabilities_json, consistency_warning) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (result["predictionId"], result["createdAt"].isoformat() if hasattr(result["createdAt"], "isoformat") else result["createdAt"], result.get("location"), result.get("latitude"), result.get("longitude"),
             result["floodProbability"], result["floodRiskLevel"], result["floodOutcome"], result["model"],
             json.dumps(_json_value(result["provenance"])), json.dumps({**inputs, "modelFeatures": result.get("inputFeatures")}), result.get("modelVersion"),
             json.dumps(result.get("riskProbabilities")) if result.get("riskProbabilities") is not None else None,
             result.get("consistencyWarning")),
        )

def get_api_predictions(limit: int, offset: int) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT prediction_id, created_at, location, latitude, longitude, flood_probability, flood_risk_level, flood_outcome, model, provenance_json, model_version, risk_probabilities_json, consistency_warning, inputs_json FROM api_prediction_records ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [{"predictionId": r["prediction_id"], "createdAt": r["created_at"], "location": r["location"],
             "latitude": r["latitude"], "longitude": r["longitude"], "floodProbability": r["flood_probability"],
             "floodRiskLevel": r["flood_risk_level"], "floodOutcome": r["flood_outcome"], "model": r["model"],
             "provenance": json.loads(r["provenance_json"]), "modelVersion": r["model_version"],
             "riskProbabilities": json.loads(r["risk_probabilities_json"]) if r["risk_probabilities_json"] else None,
             "consistencyWarning": r["consistency_warning"],
             "inputFeatures": json.loads(r["inputs_json"]).get("modelFeatures")} for r in rows]
