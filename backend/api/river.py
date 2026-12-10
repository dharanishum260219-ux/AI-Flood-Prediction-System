from datetime import datetime, timezone
from fastapi import APIRouter, Query
from ..api.data_utils import observations
from ..schemas.api import DataProvenance, Error, RiverGaugeReading
from ..database.connection import get_connection
from ..database.database import json_value, upsert_location

router = APIRouter()

@router.get("/river-level", response_model=list[RiverGaugeReading], responses={503: {"model": Error}})
def get_river_level(
    river: str | None = Query(default=None, max_length=120),
    location: str | None = Query(default=None, max_length=120),
    dhmStation: str | None = Query(default=None, max_length=80),
):
    frame = observations()
    if frame.empty:
        return []
    if river:
        frame = frame[frame.river.str.contains(river, case=False, regex=False)]
    if location:
        frame = frame[frame.location.str.contains(location, case=False, regex=False)]
    if dhmStation:
        frame = frame[frame.dhm_station.astype(str).str.casefold() == dhmStation.casefold()]
    if frame.empty:
        return []
    latest = frame.sort_values("date").groupby("location", as_index=False).tail(1)
    retrieved = datetime.now(timezone.utc)
    results = [
        RiverGaugeReading(
            river=str(row.river), basin=str(row.basin), location=str(row.location),
            dhmStation=str(row.dhm_station), latitude=float(row.latitude), longitude=float(row.longitude),
            observedAt=row.date.to_pydatetime(), available=False,
            unavailableReason="No authorized live DHM/CWC gauge feed is configured. Water level and verified warning threshold are unavailable.",
            waterLevelM=None,
            riverDischargeM3s=float(row.river_discharge_m3s) if row.river_discharge_m3s == row.river_discharge_m3s else None,
            warningThresholdM=None, thresholdStatus="unavailable",
            provenance=DataProvenance(dataSource="Bundled synthetic demonstration CSV; gauge API unavailable", dataType="simulated", isSimulated=True, retrievedAt=retrieved),
        ) for row in latest.itertuples()
    ]
    with get_connection() as db:
        for reading in results:
            location_id = reading.dhm_station or reading.location
            upsert_location(
                db, location_id=location_id, name=reading.location, river=reading.river,
                basin=reading.basin, dhm_station=reading.dhm_station,
                latitude=reading.latitude, longitude=reading.longitude,
            )
            db.execute(
                """INSERT INTO river_history
                (location_id,observed_at,water_level_m,discharge_m3s,warning_threshold_m,threshold_status,available,provenance_json,payload_json)
                SELECT ?,?,?,?,?,?,?,?,? WHERE NOT EXISTS
                (SELECT 1 FROM river_history WHERE location_id=? AND observed_at=?)""",
                (location_id, reading.observed_at.isoformat(), reading.water_level_m,
                 reading.river_discharge_m3s, reading.warning_threshold_m,
                 reading.threshold_status, int(reading.available), json_value(reading.provenance), json_value(reading),
                 location_id, reading.observed_at.isoformat()),
            )
    return results
