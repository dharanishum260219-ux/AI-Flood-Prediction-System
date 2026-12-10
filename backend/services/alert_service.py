"""Internal dashboard-only notifications created from configured model risk."""

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from uuid import uuid4

from ..database.connection import get_connection
from ..database.database import coordinate_location_id, upsert_location

logger = logging.getLogger(__name__)
RISK_NAMES = ("Low Risk", "Medium Risk", "High Risk")


def create_prediction_dashboard_alert(inputs: dict, prediction: dict) -> dict | None:
    """Store a dashboard notification when the configured risk level is met.

    This deliberately creates only an in-app dashboard item. It never sends
    email/SMS or a public warning, and labels provisional model results clearly.
    """
    try:
        minimum_level = int(os.getenv("AUTO_DASHBOARD_ALERT_RISK_LEVEL", "2"))
    except ValueError:
        logger.error("Invalid AUTO_DASHBOARD_ALERT_RISK_LEVEL; automatic alerts disabled")
        return None
    if minimum_level not in (0, 1, 2):
        logger.error("AUTO_DASHBOARD_ALERT_RISK_LEVEL must be 0, 1, or 2")
        return None
    risk_level = int(prediction["floodRiskLevel"])
    if risk_level < minimum_level:
        return None

    name = inputs.get("location") or "Selected location"
    location_id = inputs.get("dhm_station") or inputs.get("location")
    if not location_id and inputs.get("latitude") is not None and inputs.get("longitude") is not None:
        location_id = coordinate_location_id(inputs["latitude"], inputs["longitude"])
    location_id = location_id or name
    now = datetime.now(timezone.utc)
    alert_id = str(uuid4())
    dedupe_value = f"auto-dashboard:{location_id}:{risk_level}:{now.date().isoformat()}"
    dedupe_hash = hashlib.sha256(dedupe_value.encode("utf-8")).hexdigest()
    risk_name = RISK_NAMES[risk_level]
    message = (
        f"PROVISIONAL DASHBOARD NOTICE: The research Random Forest returned {risk_name} "
        f"for {name}. This model uses provisional labels and is not an official warning. "
        "Check verified local measurements and official guidance."
    )
    deliveries_json = json.dumps([{
        "channel": "dashboard", "status": "sent",
        "detail": "Stored as a provisional dashboard notice only; no external notification was sent.",
    }])

    with get_connection() as db:
        upsert_location(
            db, location_id=location_id, name=name, river=inputs.get("river"),
            basin=inputs.get("basin"), dhm_station=inputs.get("dhm_station"),
            latitude=inputs.get("latitude"), longitude=inputs.get("longitude"),
        )
        cursor = db.execute(
            """INSERT OR IGNORE INTO api_alert_records
            (alert_id,created_at,prediction_id,risk_level,location,latitude,longitude,message,duplicate,dedupe_key,deliveries_json)
            VALUES (?,?,?,?,?,?,?, ?,0,?,?)""",
            (alert_id, now.isoformat(), prediction["predictionId"], risk_level, name,
             inputs.get("latitude"), inputs.get("longitude"), message, dedupe_hash, deliveries_json),
        )
        if cursor.rowcount != 1:
            existing = db.execute("SELECT * FROM api_alert_records WHERE dedupe_key=?", (dedupe_hash,)).fetchone()
            return dict(existing) if existing else None
        db.execute(
            """INSERT INTO alerts
            (alert_id,prediction_id,location_id,created_at,risk_level,location,latitude,longitude,message,duplicate,dedupe_key,deliveries_json)
            VALUES (?,?,?,?,?,?,?,?,?,0,?,?)""",
            (alert_id, prediction["predictionId"], location_id, now.isoformat(), risk_level,
             name, inputs.get("latitude"), inputs.get("longitude"), message, dedupe_hash, deliveries_json),
        )
    return {"alertId": alert_id, "predictionId": prediction["predictionId"], "riskLevel": risk_level,
            "location": name, "message": message, "createdAt": now.isoformat()}

