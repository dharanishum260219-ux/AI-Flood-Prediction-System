from datetime import datetime, timezone
from fastapi import APIRouter, Query
from ..schemas.api import DataProvenance, Error, Weather
from ..database.connection import get_connection
from ..database.database import coordinate_location_id, json_value, upsert_location
from ..services.open_meteo import FORECAST_URL, fetch_json

router = APIRouter()
WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
    55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 80: "Rain showers",
    81: "Moderate rain showers", 82: "Violent rain showers", 95: "Thunderstorm",
    96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
}

@router.get("/weather", response_model=Weather, response_model_exclude_none=True, responses={400: {"model": Error}, 503: {"model": Error}})
async def get_weather(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
):
    data = await fetch_json(FORECAST_URL, {
        "latitude": latitude, "longitude": longitude, "current": ",".join([
            "temperature_2m", "relative_humidity_2m", "dew_point_2m", "precipitation", "weather_code",
        ]),
        "daily": "temperature_2m_mean,wind_speed_10m_max,wind_gusts_10m_max,wind_direction_10m_dominant",
        "timezone": "UTC", "forecast_days": 1,
    })
    current = data.get("current") or {}
    daily = data.get("daily") or {}
    observed = current.get("time")
    if not observed:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="Open-Meteo response had no current observation time.")
    if observed.endswith("Z") is False and "+" not in observed:
        observed += "+00:00"
    result = {
        "latitude": data.get("latitude", latitude), "longitude": data.get("longitude", longitude),
        "observedAt": observed, "temperatureC": current.get("temperature_2m"),
        "temperatureMeanC": (daily.get("temperature_2m_mean") or [None])[0],
        "relativeHumidityMeanPct": current.get("relative_humidity_2m"),
        "dewPointMeanC": current.get("dew_point_2m"),
        "windSpeedMaxKmh": (daily.get("wind_speed_10m_max") or [None])[0],
        "windGustsMaxKmh": (daily.get("wind_gusts_10m_max") or [None])[0],
        "windDirectionDominantDeg": (daily.get("wind_direction_10m_dominant") or [None])[0],
        "conditions": WEATHER_CODES.get(current.get("weather_code"), "Weather condition code unavailable"),
        "provenance": DataProvenance(dataSource="Open-Meteo Forecast API", dataType="mixed", isSimulated=False, retrievedAt=datetime.now(timezone.utc)),
    }
    with get_connection() as db:
        location_id = coordinate_location_id(latitude, longitude, db)
        upsert_location(db, location_id=location_id, name=f"{latitude:.5f}, {longitude:.5f}", latitude=latitude, longitude=longitude)
        db.execute(
            """INSERT INTO weather_history
            (location_id,observed_at,temperature_c,temperature_mean_c,relative_humidity_mean_pct,dew_point_mean_c,conditions,provenance_json,payload_json)
            SELECT ?,?,?,?,?,?,?,?,? WHERE NOT EXISTS
            (SELECT 1 FROM weather_history WHERE location_id=? AND observed_at=?)""",
            (location_id, result["observedAt"], result["temperatureC"], result["temperatureMeanC"],
             result["relativeHumidityMeanPct"], result["dewPointMeanC"], result["conditions"],
             json_value(result["provenance"]), json_value(result), location_id, result["observedAt"]),
        )
    return result
