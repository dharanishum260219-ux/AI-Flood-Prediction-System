from fastapi.testclient import TestClient

from backend.app.main import app
from backend.database.connection import get_connection


def test_river_endpoint_does_not_claim_live_level_or_threshold():
    with TestClient(app) as client:
        response = client.get("/api/river-level", params={"location": "Rasuwagadhi"})
        repeated_response = client.get("/api/river-level", params={"location": "Rasuwagadhi"})
    assert response.status_code == 200
    assert repeated_response.status_code == 200
    reading = response.json()[0]
    assert reading["available"] is False
    assert reading["waterLevelM"] is None
    assert reading["warningThresholdM"] is None
    assert reading["riverDischargeM3s"] is not None
    assert reading["provenance"]["dataType"] == "simulated"
    assert reading["provenance"]["isSimulated"] is True
    with get_connection() as db:
        stored = db.execute("SELECT available, water_level_m, COUNT(*) OVER () AS count FROM river_history LIMIT 1").fetchone()
    assert stored["available"] == 0
    assert stored["water_level_m"] is None
    assert stored["count"] == 1


def test_river_endpoint_returns_empty_list_for_unknown_station():
    with TestClient(app) as client:
        response = client.get("/api/river-level", params={"location": "Unknown place"})
    assert response.status_code == 200
    assert response.json() == []
