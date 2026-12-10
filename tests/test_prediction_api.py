from fastapi.testclient import TestClient

from backend.app.main import app
from backend.database import connection

VALID = {
    "date": "2026-12-09T12:00:00Z", "location": "Rasuwagadhi", "river": "Bhote Koshi",
    "basin": "Narayani", "dhmStation": "446.22", "latitude": 28.271297, "longitude": 85.377649,
    "elevationM": 1749, "precipitationMm": 5.2, "soilMoisture0To100cmM3m3": 0.315,
    "rainMm": 4.8, "temperatureMeanC": 12.2, "dewPointMeanC": -2.6,
    "precipitationHours": 1, "relativeHumidityMeanPct": 37,
    "windSpeedMaxKmh": 13.9, "windGustsMaxKmh": 68, "windDirectionDominantDeg": 187,
    "riverDischargeM3s": 1.4,
    "provenance": {"dataSource": "test-only median discharge sample from bundled training data", "dataType": "historical", "isSimulated": True, "retrievedAt": "2026-12-09T12:00:00Z"},
}


def test_prediction_uses_models_and_persists_result(monkeypatch, tmp_path):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "prediction.sqlite3")
    with TestClient(app) as client:
        response = client.post("/api/predict", json=VALID)
        history = client.get("/api/predictions")
    with connection.get_connection() as db:
        stored = db.execute(
            "SELECT prediction_id, location_id, flood_probability FROM predictions"
        ).fetchone()
        stored_location = db.execute(
            "SELECT name FROM locations WHERE location_id=?", ("446.22",)
        ).fetchone()
    assert response.status_code == 200
    prediction = response.json()
    assert prediction["floodOutcome"] in (0, 1)
    assert prediction["floodRiskLevel"] in (0, 1, 2)
    assert 0 <= prediction["floodProbability"] <= 1
    assert prediction["provenance"]["isSimulated"] is True
    assert history.status_code == 200
    assert history.json()[0]["predictionId"] == prediction["predictionId"]
    assert stored["prediction_id"] == prediction["predictionId"]
    assert stored["location_id"] == "446.22"
    assert stored_location["name"] == "Rasuwagadhi"


def test_prediction_meeting_configured_risk_creates_dashboard_only_alert(monkeypatch):
    monkeypatch.setenv("AUTO_DASHBOARD_ALERT_RISK_LEVEL", "0")
    with TestClient(app) as client:
        prediction = client.post("/api/predict", json=VALID)
        repeated_prediction = client.post("/api/predict", json=VALID)
        alerts = client.get("/api/alerts")
    assert prediction.status_code == 200
    assert repeated_prediction.status_code == 200
    assert alerts.status_code == 200
    alert = next(row for row in alerts.json() if row["predictionId"] == prediction.json()["predictionId"])
    assert len([row for row in alerts.json() if row["location"] == VALID["location"]]) == 1
    assert "not an official warning" in alert["message"]
    assert [delivery["channel"] for delivery in alert["deliveries"]] == ["dashboard"]


def test_prediction_rejects_missing_trained_feature():
    payload = dict(VALID)
    payload.pop("riverDischargeM3s")
    with TestClient(app) as client:
        response = client.post("/api/predict", json=payload)
    assert response.status_code == 422


def test_prediction_rejects_invalid_soil_moisture():
    payload = {**VALID, "soilMoisture0To100cmM3m3": 1.2}
    with TestClient(app) as client:
        response = client.post("/api/predict", json=payload)
    assert response.status_code == 422
