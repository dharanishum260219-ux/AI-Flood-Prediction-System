from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, HTTPException, Query
from ..schemas.api import DataProvenance, Error, Rainfall, RainfallRecord
from ..database.connection import get_connection
from ..database.database import coordinate_location_id, json_value, upsert_location
from ..services.open_meteo import ARCHIVE_URL, FORECAST_URL, fetch_json

router = APIRouter()

def _records(payload: dict, provenance: DataProvenance) -> list[RainfallRecord]:
    daily = payload.get("daily") or {}
    times = daily.get("time") or []
    rain = daily.get("rain_sum") or [None] * len(times)
    precip = daily.get("precipitation_sum") or [None] * len(times)
    return [RainfallRecord(date=day, rainMm=rain[i], precipitationMm=precip[i], provenance=provenance) for i, day in enumerate(times)]

@router.get("/rainfall", response_model=Rainfall, response_model_exclude_none=True, responses={400: {"model": Error}, 503: {"model": Error}})
async def get_rainfall(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    startDate: date | None = None,
    endDate: date | None = None,
    forecastDays: int = Query(default=7, ge=1, le=14),
):
    today = date.today()
    history_start = startDate or (today - timedelta(days=7))
    history_end = endDate or (today - timedelta(days=1))
    if history_start > history_end:
        raise HTTPException(status_code=400, detail="startDate must be on or before endDate.")
    if history_end >= today:
        raise HTTPException(status_code=400, detail="endDate must be before today for historical rainfall.")

    forecast = await fetch_json(FORECAST_URL, {
        "latitude": latitude, "longitude": longitude,
        "current": "precipitation", "daily": "precipitation_sum,rain_sum",
        "forecast_days": forecastDays, "timezone": "UTC",
    })
    archive = await fetch_json(ARCHIVE_URL, {
        "latitude": latitude, "longitude": longitude,
        "start_date": history_start.isoformat(), "end_date": history_end.isoformat(),
        "daily": "precipitation_sum,rain_sum", "timezone": "UTC",
    })
    retrieved = datetime.now(timezone.utc)
    history_source = DataProvenance(dataSource="Open-Meteo Historical Weather API", dataType="historical", isSimulated=False, retrievedAt=retrieved)
    forecast_source = DataProvenance(dataSource="Open-Meteo Forecast API", dataType="forecast", isSimulated=False, retrievedAt=retrieved)
    history = _records(archive, history_source)
    projected = _records(forecast, forecast_source)
    current = (forecast.get("current") or {}).get("precipitation")
    known_rain = [record.rain_mm for record in history if record.rain_mm is not None]
    accumulated = round(sum(known_rain), 2) if known_rain else None
    result = Rainfall(
        latitude=forecast.get("latitude", latitude), longitude=forecast.get("longitude", longitude),
        currentPrecipitationMm=current, accumulatedRainfallMm=accumulated,
        history=history, forecast=projected,
        provenance=DataProvenance(dataSource="Open-Meteo Forecast and Historical Weather APIs", dataType="mixed", isSimulated=False, retrievedAt=retrieved),
    )
    with get_connection() as db:
        location_id = coordinate_location_id(latitude, longitude, db)
        upsert_location(db, location_id=location_id, name=f"{latitude:.5f}, {longitude:.5f}", latitude=latitude, longitude=longitude)
        for record in [*result.history, *result.forecast]:
            db.execute(
                """INSERT INTO rainfall_history
                (location_id,record_date,rain_mm,precipitation_mm,data_type,provenance_json,payload_json)
                VALUES (?,?,?,?,?,?,?) ON CONFLICT(location_id,record_date,data_type) DO UPDATE SET
                rain_mm=excluded.rain_mm, precipitation_mm=excluded.precipitation_mm,
                provenance_json=excluded.provenance_json, payload_json=excluded.payload_json""",
                (location_id, record.date.isoformat(), record.rain_mm, record.precipitation_mm,
                 record.provenance.data_type, json_value(record.provenance), json_value(record)),
            )
    return result
