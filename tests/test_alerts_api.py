from fastapi.testclient import TestClient

from backend.app.main import app
from backend.database import connection

ALERT = {"riskLevel": 2, "location": "Rasuwagadhi", "latitude": 28.271297,
         "longitude": 85.377649, "channels": ["dashboard", "email", "sms"]}


def test_alert_creation_requires_key(monkeypatch):
    monkeypatch.setenv("ALERT_API_KEY", "expected-secret")
    with TestClient(app) as client:
        missing = client.post("/api/alerts", json=ALERT)
        invalid = client.post("/api/alerts", json=ALERT, headers={"X-API-Key": "wrong"})
    assert missing.status_code == 401
    assert invalid.status_code == 401


def test_alert_stores_once_and_lists_dashboard_delivery(monkeypatch, tmp_path):
    monkeypatch.setenv("ALERT_API_KEY", "expected-secret")
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "alerts.sqlite3")
    headers = {"X-API-Key": "expected-secret"}
    with TestClient(app) as client:
        first = client.post("/api/alerts", json=ALERT, headers=headers)
        second = client.post("/api/alerts", json=ALERT, headers=headers)
        history = client.get("/api/alerts", params={"riskLevel": 2, "location": "Rasuwagadhi"})
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    deliveries = first.json()["deliveries"]
    assert next(d for d in deliveries if d["channel"] == "dashboard")["status"] == "sent"
    assert all(d["status"] == "not_configured" for d in deliveries if d["channel"] in {"email", "sms"})
    assert len(history.json()) == 1


def test_alert_creation_fails_closed_when_secret_not_configured(monkeypatch):
    for value in (None, "replace-with-a-long-random-secret"):
        if value is None:
            monkeypatch.delenv("ALERT_API_KEY", raising=False)
        else:
            monkeypatch.setenv("ALERT_API_KEY", value)
        with TestClient(app) as client:
            response = client.post("/api/alerts", json=ALERT, headers={"X-API-Key": "anything"})
        assert response.status_code == 503


def test_alert_cannot_upgrade_a_stored_low_risk_prediction(monkeypatch, tmp_path):
    import json
    from datetime import datetime, timezone

    monkeypatch.setenv("ALERT_API_KEY", "expected-secret")
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "alerts.sqlite3")
    with TestClient(app) as client:
        with connection.get_connection() as db:
            db.execute(
                "INSERT INTO api_prediction_records (prediction_id, created_at, flood_probability, flood_risk_level, flood_outcome, model, provenance_json, inputs_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("pred-low", datetime.now(timezone.utc).isoformat(), 0.1, 0, 0, "test", "{}", "{}"),
            )
        response = client.post("/api/alerts", json={**ALERT, "predictionId": "pred-low"}, headers={"X-API-Key": "expected-secret"})
    assert response.status_code == 403
