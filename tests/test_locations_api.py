from fastapi.testclient import TestClient

from backend.app.main import app


def test_locations_search_returns_map_markers():
    with TestClient(app) as client:
        response = client.get("/api/locations", params={"query": "Rasuwagadhi"})
    assert response.status_code == 200
    locations = response.json()
    assert len(locations) == 1
    location = locations[0]
    assert location["name"] == "Rasuwagadhi"
    assert location["latitude"] == 28.271297
    assert location["marker"]["category"] == "location"


def test_locations_can_find_nearest_marker():
    with TestClient(app) as client:
        response = client.get("/api/locations", params={"latitude": 28.27, "longitude": 85.38})
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Rasuwagadhi"


def test_invalid_location_search_and_incomplete_coordinate_pair():
    with TestClient(app) as client:
        missing = client.get("/api/locations", params={"query": "no matching station"})
        incomplete = client.get("/api/locations", params={"latitude": 28.27})
    assert missing.status_code == 200
    assert missing.json() == []
    assert incomplete.status_code == 400
