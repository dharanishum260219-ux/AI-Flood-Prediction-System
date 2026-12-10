import json
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.database.connection import get_connection


def test_chart_history_reads_selected_station_from_sqlite():
    provenance = json.dumps({
        "dataSource": "test fixture", "dataType": "historical",
        "isSimulated": False, "retrievedAt": "2026-12-01T00:00:00Z",
    })
    with TestClient(app) as client:
        with get_connection() as db:
            db.execute(
                "INSERT INTO rainfall_history (location_id,record_date,rain_mm,precipitation_mm,data_type,provenance_json,payload_json) VALUES (?,?,?,?,?,?,?)",
                ("station-a", "2026-12-01", 12.5, 13.0, "historical", provenance, "{}"),
            )
            db.execute(
                "INSERT INTO river_history (location_id,observed_at,water_level_m,threshold_status,available,provenance_json,payload_json) VALUES (?,?,?,?,?,?,?)",
                ("station-a", "2026-12-01T00:00:00Z", 3.4, "below", 1, provenance, "{}"),
            )
            db.execute(
                """INSERT INTO predictions (prediction_id,location_id,created_at,observation_date,flood_probability,
                risk_level,flood_outcome,actual_outcome,model,provenance_json,inputs_json)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                ("pred-a", "station-a", "2026-12-01T01:00:00Z", "2026-12-01", 0.72,
                 2, 1, None, "Random Forest", provenance, "{}"),
            )
        response = client.get("/api/history", params={"locationId": "station-a"})

    assert response.status_code == 200
    body = response.json()
    assert body["locationId"] == "station-a"
    assert body["rainfall"][0]["rainMm"] == 12.5
    assert body["riverLevels"][0]["waterLevelM"] == 3.4
    assert body["predictions"][0]["predictedOutcome"] == 1
    assert body["predictions"][0]["actualOutcome"] is None


def test_chart_history_returns_empty_arrays_for_location_without_records():
    with TestClient(app) as client:
        response = client.get("/api/history", params={"locationId": "empty-station"})
    assert response.status_code == 200
    assert response.json() == {
        "locationId": "empty-station", "rainfall": [], "riverLevels": [], "predictions": [],
    }


def test_chart_history_preserves_a_rising_measured_level_series():
    provenance = json.dumps({
        "dataSource": "test gauge fixture", "dataType": "historical",
        "isSimulated": False, "retrievedAt": "2026-12-01T00:00:00Z",
    })
    with TestClient(app) as client:
        with get_connection() as db:
            for timestamp, level in (
                ("2026-12-01T00:00:00Z", 1.1),
                ("2026-12-01T01:00:00Z", 1.5),
                ("2026-12-01T02:00:00Z", 2.0),
            ):
                db.execute(
                    """INSERT INTO river_history
                    (location_id,observed_at,water_level_m,threshold_status,available,provenance_json,payload_json)
                    VALUES (?,?,?,?,?,?,?)""",
                    ("rising-station", timestamp, level, "below", 1, provenance, "{}"),
                )
        response = client.get("/api/history", params={"locationId": "rising-station"})
    assert response.status_code == 200
    assert [point["waterLevelM"] for point in response.json()["riverLevels"]] == [1.1, 1.5, 2.0]


def test_chart_history_reports_database_unavailable(monkeypatch):
    from backend.api import history

    def unavailable_connection():
        raise OSError("database unavailable")

    monkeypatch.setattr(history, "get_connection", unavailable_connection)
    with TestClient(app) as client:
        response = client.get("/api/history")
    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["message"]
