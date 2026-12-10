from datetime import date, timedelta
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.api import rainfall
from backend.database.connection import get_connection


def test_rainfall_combines_live_history_and_forecast(monkeypatch):
    async def fake_fetch(url, params):
        if url == rainfall.FORECAST_URL:
            return {"latitude": 28.27, "longitude": 85.38,
                    "current": {"precipitation": 1.2},
                    "daily": {"time": ["2026-12-09"], "rain_sum": [4.0], "precipitation_sum": [4.5]}}
        return {"daily": {"time": ["2026-12-07", "2026-12-08"], "rain_sum": [2.0, 3.0], "precipitation_sum": [2.2, 3.1]}}

    monkeypatch.setattr(rainfall, "fetch_json", fake_fetch)
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=1)
    with TestClient(app) as client:
        response = client.get("/api/rainfall", params={
            "latitude": 28.27, "longitude": 85.38,
            "startDate": start.isoformat(), "endDate": end.isoformat(), "forecastDays": 5,
        })
    assert response.status_code == 200
    body = response.json()
    assert body["currentPrecipitationMm"] == 1.2
    assert body["accumulatedRainfallMm"] == 5
    assert body["history"][0]["provenance"]["dataType"] == "historical"
    assert body["forecast"][0]["provenance"]["dataType"] == "forecast"
    with get_connection() as db:
        stored_count = db.execute("SELECT COUNT(*) AS count FROM rainfall_history").fetchone()["count"]
    assert stored_count == 3


def test_rainfall_rejects_reversed_dates():
    with TestClient(app) as client:
        response = client.get("/api/rainfall", params={
            "latitude": 28.27, "longitude": 85.38,
            "startDate": "2026-12-08", "endDate": "2026-12-07",
        })
    assert response.status_code == 400


def test_rainfall_provider_unavailable_returns_503(monkeypatch):
    from fastapi import HTTPException

    async def fail_fetch(url, params):
        raise HTTPException(status_code=503, detail="provider offline")

    monkeypatch.setattr(rainfall, "fetch_json", fail_fetch)
    end = date.today() - timedelta(days=1)
    with TestClient(app) as client:
        response = client.get("/api/rainfall", params={
            "latitude": 28.27, "longitude": 85.38,
            "startDate": end.isoformat(), "endDate": end.isoformat(),
        })
    assert response.status_code == 503
    assert "provider offline" in response.json()["message"]


def test_heavy_rainfall_provider_value_is_preserved(monkeypatch):
    async def fake_fetch(url, params):
        if url == rainfall.FORECAST_URL:
            return {"latitude": 28.27, "longitude": 85.38,
                    "current": {"precipitation": 95.0},
                    "daily": {"time": [date.today().isoformat()], "rain_sum": [180.0], "precipitation_sum": [195.0]}}
        end = date.today() - timedelta(days=1)
        return {"daily": {"time": [end.isoformat()], "rain_sum": [140.0], "precipitation_sum": [150.0]}}

    monkeypatch.setattr(rainfall, "fetch_json", fake_fetch)
    with TestClient(app) as client:
        response = client.get("/api/rainfall", params={"latitude": 28.27, "longitude": 85.38})
    assert response.status_code == 200
    body = response.json()
    assert body["currentPrecipitationMm"] == 95.0
    assert body["forecast"][0]["rainMm"] == 180.0
    assert body["history"][0]["rainMm"] == 140.0
