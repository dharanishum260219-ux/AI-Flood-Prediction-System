"""Authenticated dashboard-alert creation with persistent idempotency."""
import hashlib
import json
import os
import secrets
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from fastapi.security import APIKeyHeader
from ..database.connection import get_connection
from ..database.database import coordinate_location_id, upsert_location
from ..schemas.api import Alert, AlertRequest, Error, NotificationDelivery

router = APIRouter()
api_key_header = APIKeyHeader(name="X-API-Key", scheme_name="AlertApiKey", auto_error=False)

def _authenticate(value: str | None) -> None:
    expected = os.getenv("ALERT_API_KEY", "")
    if not expected or expected == "replace-with-a-long-random-secret":
        raise HTTPException(status_code=503, detail="Alert API authentication is not configured on the server.")
    if not value or not secrets.compare_digest(value, expected):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key.")

def _alert_from_row(row) -> dict:
    return {
        "alertId": row["alert_id"], "predictionId": row["prediction_id"],
        "riskLevel": row["risk_level"], "location": row["location"],
        "latitude": row["latitude"], "longitude": row["longitude"],
        "message": row["message"], "createdAt": row["created_at"],
        "duplicate": bool(row["duplicate"]), "deliveries": json.loads(row["deliveries_json"]),
    }

@router.get("/alerts", response_model=list[Alert], response_model_exclude_none=True, responses={503: {"model": Error}})
def list_alerts(
    riskLevel: int | None = Query(default=None, ge=0, le=2),
    location: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
):
    clauses, values = [], []
    if riskLevel is not None:
        clauses.append("risk_level = ?"); values.append(riskLevel)
    if location:
        clauses.append("location LIKE ?"); values.append(f"%{location}%")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with get_connection() as db:
        rows = db.execute(f"SELECT * FROM api_alert_records{where} ORDER BY created_at DESC LIMIT ?", (*values, limit)).fetchall()
    return [_alert_from_row(row) for row in rows]

@router.post("/alerts", response_model=Alert, status_code=201, responses={200: {"model": Alert}, 400: {"model": Error}, 401: {"model": Error, "description": "Missing or invalid API key"}, 403: {"model": Error, "description": "Forbidden alert"}, 503: {"model": Error}})
def create_alert(
    payload: AlertRequest,
    response: Response,
    x_api_key: str | None = Depends(api_key_header),
):
    _authenticate(x_api_key)
    if payload.risk_level != 2:
        raise HTTPException(status_code=400, detail="Dashboard alerts are generated only for supplied High Risk class 2.")
    prediction = None
    if payload.prediction_id:
        with get_connection() as db:
            prediction = db.execute("SELECT location, flood_risk_level FROM api_prediction_records WHERE prediction_id=?", (payload.prediction_id,)).fetchone()
        if prediction is None:
            raise HTTPException(status_code=400, detail="predictionId does not identify a stored prediction.")
        if prediction["flood_risk_level"] != payload.risk_level:
            raise HTTPException(status_code=403, detail="riskLevel cannot be raised above or changed from the stored prediction.")
        if prediction["location"] and prediction["location"].casefold() != payload.location.casefold():
            raise HTTPException(status_code=403, detail="location cannot be changed from the stored prediction.")

    now = datetime.now(timezone.utc)
    dedupe = payload.deduplication_key or (
        f"prediction:{payload.prediction_id}" if payload.prediction_id
        else f"{payload.location.casefold()}|{payload.risk_level}|{now.date().isoformat()}"
    )
    dedupe_hash = hashlib.sha256(dedupe.encode("utf-8")).hexdigest()
    deliveries = [
        NotificationDelivery(channel=channel, status="sent" if channel == "dashboard" else "not_configured",
                             detail="Stored for dashboard display." if channel == "dashboard" else "No email/SMS provider is configured; no message was sent.")
        for channel in payload.channels
    ]
    alert_id = str(uuid4())
    message = payload.message or f"High flood risk reported for {payload.location}. Follow official local guidance."
    with get_connection() as db:
        cursor = db.execute(
            "INSERT OR IGNORE INTO api_alert_records (alert_id, created_at, prediction_id, risk_level, location, latitude, longitude, message, duplicate, dedupe_key, deliveries_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
            (alert_id, now.isoformat(), payload.prediction_id, payload.risk_level, payload.location, payload.latitude,
             payload.longitude, message, dedupe_hash, json.dumps([d.model_dump(mode="json", by_alias=True) for d in deliveries])),
        )
        if cursor.rowcount == 1:
            row = db.execute("SELECT * FROM api_alert_records WHERE alert_id=?", (alert_id,)).fetchone()
            location_id = (
                coordinate_location_id(payload.latitude, payload.longitude, db)
                if payload.latitude is not None and payload.longitude is not None
                else payload.location
            )
            upsert_location(
                db, location_id=location_id, name=payload.location,
                latitude=payload.latitude, longitude=payload.longitude,
            )
            db.execute(
                """INSERT INTO alerts
                (alert_id,prediction_id,location_id,created_at,risk_level,location,latitude,longitude,message,duplicate,dedupe_key,deliveries_json)
                VALUES (?,?,?,?,?,?,?,?,?,0,?,?)""",
                (alert_id, payload.prediction_id, location_id, now.isoformat(), payload.risk_level,
                 payload.location, payload.latitude, payload.longitude, message, dedupe_hash,
                 json.dumps([d.model_dump(mode="json", by_alias=True) for d in deliveries])),
            )
            response.status_code = status.HTTP_201_CREATED
            duplicate = False
        else:
            row = db.execute("SELECT * FROM api_alert_records WHERE dedupe_key=?", (dedupe_hash,)).fetchone()
            response.status_code = status.HTTP_200_OK
            duplicate = True
    result = _alert_from_row(row)
    result["duplicate"] = duplicate
    return result
