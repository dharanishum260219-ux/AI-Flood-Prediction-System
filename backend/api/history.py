"""Database-backed time series for the React historical charts."""

import json
import logging
from fastapi import APIRouter, HTTPException, Query

from ..database.connection import get_connection
from ..schemas.api import ChartHistory, Error

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get(
    "/history",
    response_model=ChartHistory,
    responses={503: {"model": Error}},
)
def get_chart_history(
    location_id: str | None = Query(default=None, alias="locationId", max_length=120),
    limit: int = Query(default=180, ge=1, le=500),
):
    try:
        with get_connection() as db:
            rainfall_filter = "WHERE location_id = ? AND data_type = 'historical'" if location_id else "WHERE data_type = 'historical'"
            river_filter = "WHERE location_id = ? AND available = 1 AND water_level_m IS NOT NULL" if location_id else "WHERE available = 1 AND water_level_m IS NOT NULL"
            prediction_filter = "WHERE location_id = ?" if location_id else ""
            values = (location_id, limit) if location_id else (limit,)
            rainfall_rows = db.execute(
                f"""SELECT * FROM (SELECT location_id,record_date,rain_mm,precipitation_mm,data_type,provenance_json
                FROM rainfall_history {rainfall_filter} ORDER BY record_date DESC LIMIT ?) ORDER BY record_date""",
                values,
            ).fetchall()
            river_rows = db.execute(
                f"""SELECT * FROM (SELECT location_id,observed_at,water_level_m,warning_threshold_m,threshold_status,provenance_json
                FROM river_history {river_filter} ORDER BY observed_at DESC LIMIT ?) ORDER BY observed_at""",
                values,
            ).fetchall()
            prediction_rows = db.execute(
                f"""SELECT * FROM (SELECT prediction_id,location_id,created_at,flood_probability,risk_level,flood_outcome,
                actual_outcome,model,provenance_json FROM predictions {prediction_filter}
                ORDER BY created_at DESC LIMIT ?) ORDER BY created_at""",
                values,
            ).fetchall()
    except Exception as exc:
        logger.exception("Could not retrieve chart history from SQLite")
        raise HTTPException(status_code=503, detail="Historical chart data is temporarily unavailable.") from exc

    return {
        "locationId": location_id,
        "rainfall": [{
            "locationId": row["location_id"], "date": row["record_date"],
            "rainMm": row["rain_mm"], "precipitationMm": row["precipitation_mm"],
            "dataType": row["data_type"], "provenance": json.loads(row["provenance_json"]),
        } for row in rainfall_rows if not json.loads(row["provenance_json"]).get("isSimulated", False)],
        "riverLevels": [{
            "locationId": row["location_id"], "observedAt": row["observed_at"],
            "waterLevelM": row["water_level_m"], "warningThresholdM": row["warning_threshold_m"],
            "thresholdStatus": row["threshold_status"], "provenance": json.loads(row["provenance_json"]),
        } for row in river_rows if not json.loads(row["provenance_json"]).get("isSimulated", False)],
        "predictions": [{
            "predictionId": row["prediction_id"], "locationId": row["location_id"],
            "createdAt": row["created_at"], "floodProbability": row["flood_probability"],
            "floodRiskLevel": row["risk_level"], "predictedOutcome": row["flood_outcome"],
            "actualOutcome": row["actual_outcome"], "model": row["model"],
            "provenance": json.loads(row["provenance_json"]),
        } for row in prediction_rows],
    }
