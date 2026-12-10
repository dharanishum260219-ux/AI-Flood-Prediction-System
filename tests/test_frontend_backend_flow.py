from datetime import date, timedelta

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.api import rainfall, weather

DEMO_RIVER_DISCHARGE_M3S = 1.4  # Median of the bundled training split; a test input, not a live gauge reading.


class HighRiskModel:
    classes_ = [0, 1, 2]

    def predict_proba(self, frame):
        return [[0.02, 0.08, 0.90]]


def test_location_to_saved_prediction_and_dashboard_alert(monkeypatch):
    today = date.today()
    yesterday = today - timedelta(days=1)

    async def fake_weather(url, params):
        return {
            "latitude": params["latitude"], "longitude": params["longitude"],
            "current": {"time": f"{today.isoformat()}T12:00", "temperature_2m": 18.5,
                        "relative_humidity_2m": 68, "dew_point_2m": 12.1,
                        "precipitation": 1.2, "weather_code": 3},
            "daily": {"temperature_2m_mean": [17.1], "wind_speed_10m_max": [8.4],
                      "wind_gusts_10m_max": [14.0], "wind_direction_10m_dominant": [190]},
        }

    async def fake_rainfall(url, params):
        if url == rainfall.FORECAST_URL:
            return {"latitude": params["latitude"], "longitude": params["longitude"],
                    "current": {"precipitation": 1.2},
                    "daily": {"time": [today.isoformat()], "rain_sum": [4.0], "precipitation_sum": [4.5]}}
        return {"daily": {"time": [yesterday.isoformat()], "rain_sum": [2.0], "precipitation_sum": [2.2]}}

    monkeypatch.setattr(weather, "fetch_json", fake_weather)
    monkeypatch.setattr(rainfall, "fetch_json", fake_rainfall)
    monkeypatch.setenv("AUTO_DASHBOARD_ALERT_RISK_LEVEL", "2")

    with TestClient(app) as client:
        locations = client.get("/api/locations", params={"query": "Rasuwagadhi"})
        selected = locations.json()[0]
        weather_response = client.get("/api/weather", params={"latitude": selected["latitude"], "longitude": selected["longitude"]})
        rainfall_response = client.get("/api/rainfall", params={"latitude": selected["latitude"], "longitude": selected["longitude"]})
        river_response = client.get("/api/river-level", params={"location": selected["name"]})

        client.app.state.risk_model["model"] = HighRiskModel()
        payload = {
            "date": f"{today.isoformat()}T12:00:00Z", "location": selected["name"],
            "river": selected["river"], "basin": selected["basin"],
            "dhmStation": selected["dhmStation"], "latitude": selected["latitude"],
            "longitude": selected["longitude"], "elevationM": selected["elevationM"],
            "precipitationMm": 1.2, "rainMm": 4.0, "temperatureMeanC": 17.1,
            "relativeHumidityMeanPct": 68, "riverDischargeM3s": DEMO_RIVER_DISCHARGE_M3S,
            "soilMoisture0To100cmM3m3": 0.315,
            "provenance": {"dataSource": "integration test", "dataType": "mixed",
                           "isSimulated": True, "retrievedAt": f"{today.isoformat()}T12:00:00Z"},
        }
        prediction_response = client.post("/api/predict", json=payload)
        prediction = prediction_response.json()
        prediction_history = client.get("/api/predictions")
        alert_history = client.get("/api/alerts")
        chart_history = client.get("/api/history", params={"locationId": selected["locationId"]})

    assert locations.status_code == 200
    assert weather_response.status_code == 200
    assert rainfall_response.status_code == 200
    assert river_response.status_code == 200
    assert river_response.json()[0]["available"] is False
    assert prediction_response.status_code == 200
    assert prediction["floodRiskLevel"] == 2
    assert prediction_history.json()[0]["predictionId"] == prediction["predictionId"]
    alert = next(item for item in alert_history.json() if item["predictionId"] == prediction["predictionId"])
    assert "not an official warning" in alert["message"]
    assert [item["channel"] for item in alert["deliveries"]] == ["dashboard"]
    assert chart_history.status_code == 200
    assert chart_history.json()["rainfall"]
    assert chart_history.json()["predictions"][0]["predictionId"] == prediction["predictionId"]
    assert chart_history.json()["riverLevels"] == []
