from fastapi import APIRouter, HTTPException, Query
from .data_utils import observations
from ..database.connection import get_connection
from ..database.database import upsert_location
from ..schemas.api import Error, Location

router = APIRouter()

@router.get("/locations", response_model=list[Location], response_model_exclude_none=True, responses={400: {"model": Error}})
def search_locations(
    query: str | None = Query(default=None, max_length=100),
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
):
    frame = observations()
    if (latitude is None) != (longitude is None):
        raise HTTPException(status_code=400, detail="latitude and longitude must be provided together.")
    if frame.empty:
        return []
    latest = frame.sort_values("date").groupby("location", as_index=False).tail(1)
    if query and query.strip():
        match = latest.location.str.contains(query.strip(), case=False, regex=False)
        for column in ("river", "basin", "dhm_station"):
            if column in latest:
                match |= latest[column].fillna("").astype(str).str.contains(query.strip(), case=False, regex=False)
        latest = latest[match]
    if latitude is not None:
        latest = latest.assign(_distance=(latest.latitude - latitude) ** 2 + (latest.longitude - longitude) ** 2)
        latest = latest.sort_values("_distance").head(1)
    results = []
    for row in latest.to_dict(orient="records"):
        location = {
            "locationId": str(row.get("dhm_station") or row["location"]),
            "name": row["location"], "river": row.get("river"), "basin": row.get("basin"),
            "dhmStation": str(row["dhm_station"]) if row.get("dhm_station") is not None else None,
            "latitude": float(row["latitude"]), "longitude": float(row["longitude"]),
            "elevationM": float(row["elevation_m"]) if row.get("elevation_m") is not None else None,
            "information": "Station location from the bundled historical dataset.",
            "marker": {"latitude": float(row["latitude"]), "longitude": float(row["longitude"]), "label": row["location"], "category": "location"},
        }
        results.append(location)
    if results:
        with get_connection() as db:
            for location in results:
                upsert_location(
                    db, location_id=location["locationId"], name=location["name"],
                    river=location.get("river"), basin=location.get("basin"),
                    dhm_station=location.get("dhmStation"), latitude=location["latitude"],
                    longitude=location["longitude"], elevation_m=location.get("elevationM"),
                    information=location.get("information"),
                )
    return results
