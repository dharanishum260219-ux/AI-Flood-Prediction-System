from fastapi.testclient import TestClient

from backend.app.main import app
from backend.api import weather
from backend.database.connection import get_connection


def test_weather_returns_live_open_meteo_data(monkeypatch):
    async def fake_fetch(url, params):
        assert url == weather.FORECAST_URL
        assert "temperature_2m" in params["current"]
        return {"latitude": 28.27, "longitude": 85.38, "current": {
            "time": "2026-12-09T12:00", "temperature_2m": 18.5, "relative_humidity_2m": 68,
            "dew_point_2m": 12.1, "wind_speed_10m": 7.0, "wind_gusts_10m": 12.4,
            "wind_direction_10m": 180, "weather_code": 3,
        }, "daily": {"temperature_2m_mean": [17.1], "wind_speed_10m_max": [8.4],
                    "wind_gusts_10m_max": [14.0], "wind_direction_10m_dominant": [190]}}

    monkeypatch.setattr(weather, "fetch_json", fake_fetch)
    with TestClient(app) as client:
        response = client.get("/api/weather", params={"latitude": 28.27, "longitude": 85.38})
        repeated_response = client.get("/api/weather", params={"latitude": 28.27, "longitude": 85.38})
    assert response.status_code == 200
    assert repeated_response.status_code == 200
    body = response.json()
    assert body["temperatureC"] == 18.5
    assert body["temperatureMeanC"] == 17.1
    assert body["conditions"] == "Overcast"
    assert body["provenance"]["dataType"] == "mixed"
    with get_connection() as db:
        stored = db.execute("SELECT temperature_c, COUNT(*) OVER () AS count FROM weather_history").fetchone()
    assert stored["temperature_c"] == 18.5
    assert stored["count"] == 1


def test_weather_provider_failure_is_503(monkeypatch):
    from fastapi import HTTPException

    async def fail_fetch(url, params):
        raise HTTPException(status_code=503, detail="provider offline")

    monkeypatch.setattr(weather, "fetch_json", fail_fetch)
    with TestClient(app) as client:
        response = client.get("/api/weather", params={"latitude": 28.27, "longitude": 85.38})
    assert response.status_code == 503


def test_open_meteo_timeout_is_reported_as_unavailable(monkeypatch):
    import httpx
    from fastapi import HTTPException
    from backend.services import open_meteo

    class OfflineClient:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, *args, **kwargs):
            raise httpx.TimeoutException("timed out")

    monkeypatch.setattr(open_meteo.httpx, "AsyncClient", OfflineClient)
    with TestClient(app) as client:
        response = client.get("/api/weather", params={"latitude": 28.27, "longitude": 85.38})
    assert response.status_code == 503
    assert "unavailable" in response.json()["message"]
