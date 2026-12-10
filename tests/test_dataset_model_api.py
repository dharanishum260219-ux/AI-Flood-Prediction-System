from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.database import connection
from backend.train_model import FEATURES


def test_dataset_model_endpoint_returns_all_three_categories_and_persists(monkeypatch, tmp_path):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "dataset-model.sqlite3")
    validation_path = Path(__file__).resolve().parents[1] / "data" / "splits" / "flood_data_validation.csv"
    validation = pd.read_csv(validation_path)
    expected_categories = {0: "Low Risk", 1: "Moderate Risk", 2: "High Risk"}

    with TestClient(app) as client:
        status = client.get("/api/model-status")
        assert status.status_code == 200
        assert status.json()["trained_model_ready"] is True
        model = client.app.state.risk_model["model"]
        predicted_classes = model.predict(validation[FEATURES])
        responses = []
        for risk_class, category in expected_categories.items():
            row_index = next(index for index, value in enumerate(predicted_classes) if int(value) == risk_class)
            row = validation.iloc[row_index]
            payload = {
                "date": str(row["date"])[:10],
                "location": str(row["location"]),
                **{feature: float(row[feature]) for feature in FEATURES},
            }
            response = client.post("/api/model/predict", json=payload)
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["category"] == category
            assert 0 <= body["probability"] <= 1
            assert 0 <= body["probability_percent"] <= 100
            responses.append(body)

            flood_prediction = client.post("/api/predict", json={
                "date": f"{str(row['date'])[:10]}T12:00:00Z",
                "location": str(row["location"]),
                "river": str(row.get("river", "")),
                "basin": str(row.get("basin", "")),
                "dhmStation": str(row.get("dhm_station", "")),
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "elevationM": float(row["elevation_m"]),
                "precipitationMm": float(row["precipitation_mm"]),
                "rainMm": float(row["rain_mm"]),
                "temperatureMeanC": float(row["temperature_mean_c"]),
                "relativeHumidityMeanPct": float(row["relative_humidity_mean_pct"]),
                "riverDischargeM3s": float(row["river_discharge_m3s"]),
                "soilMoisture0To100cmM3m3": float(row["soil_moisture_0_100cm_m3m3"]),
                "provenance": {
                    "dataSource": "Validation split test row",
                    "dataType": "historical",
                    "isSimulated": True,
                    "retrievedAt": f"{str(row['date'])[:10]}T12:00:00Z",
                },
            })
            assert flood_prediction.status_code == 200, flood_prediction.text
            flood_body = flood_prediction.json()
            assert flood_body["floodRiskLevel"] == risk_class
            assert flood_body["floodOutcome"] in (0, 1)
            assert 0 <= flood_body["floodProbability"] <= 1

        missing_feature = client.post("/api/model/predict", json={"date": "2025-07-26", "location": "Bahrabise"})

    assert missing_feature.status_code == 422
    assert len(responses) == 3
    with connection.get_connection() as db:
        saved = db.execute("SELECT COUNT(*) AS count FROM prediction_history").fetchone()["count"]
        api_saved = db.execute("SELECT COUNT(*) AS count FROM predictions").fetchone()["count"]
    assert saved == 3
    assert api_saved == 3
