from fastapi.testclient import TestClient

from backend.app.main import app
from backend.api import routes
from backend.database import connection


def test_health_reports_model_and_database(monkeypatch, tmp_path):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "health.sqlite3")
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "modelReady": True,
        "databaseReady": True,
    }


def test_health_marks_database_failure_degraded(monkeypatch):
    def fail_connection():
        raise OSError("database unavailable")

    monkeypatch.setattr(routes, "get_connection", fail_connection)
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["databaseReady"] is False
