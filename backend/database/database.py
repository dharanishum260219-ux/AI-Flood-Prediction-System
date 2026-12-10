"""Canonical SQLite schema and persistence helpers for FloodWatch.

The application historically kept API predictions and alerts in tables prefixed
with ``api_``. Those tables remain in place for compatibility; this module adds
the normalized tables used for location-linked environmental history.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any


def initialize_schema(db) -> None:
    """Create the six application tables and their lookup indexes."""
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS locations (
            location_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            river TEXT,
            basin TEXT,
            dhm_station TEXT,
            latitude REAL,
            longitude REAL,
            elevation_m REAL,
            information TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_id TEXT NOT NULL UNIQUE,
            location_id TEXT,
            created_at TEXT NOT NULL,
            observation_date TEXT,
            flood_probability REAL NOT NULL CHECK(flood_probability BETWEEN 0 AND 1),
            risk_level INTEGER NOT NULL CHECK(risk_level BETWEEN 0 AND 2),
            flood_outcome INTEGER NOT NULL CHECK(flood_outcome IN (0, 1)),
            model TEXT NOT NULL,
            rain_mm REAL,
            precipitation_mm REAL,
            temperature_mean_c REAL,
            relative_humidity_mean_pct REAL,
            river_discharge_m3s REAL,
            soil_moisture_0_100cm_m3m3 REAL,
            provenance_json TEXT NOT NULL,
            inputs_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS weather_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            temperature_c REAL,
            temperature_mean_c REAL,
            relative_humidity_mean_pct REAL,
            dew_point_mean_c REAL,
            conditions TEXT,
            provenance_json TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS rainfall_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id TEXT NOT NULL,
            record_date TEXT NOT NULL,
            rain_mm REAL,
            precipitation_mm REAL,
            data_type TEXT NOT NULL,
            provenance_json TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            UNIQUE(location_id, record_date, data_type)
        );
        CREATE TABLE IF NOT EXISTS river_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            water_level_m REAL,
            discharge_m3s REAL,
            warning_threshold_m REAL,
            threshold_status TEXT NOT NULL,
            available INTEGER NOT NULL CHECK(available IN (0, 1)),
            provenance_json TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_id TEXT NOT NULL UNIQUE,
            prediction_id TEXT,
            location_id TEXT,
            created_at TEXT NOT NULL,
            risk_level INTEGER NOT NULL CHECK(risk_level BETWEEN 0 AND 2),
            location TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            message TEXT NOT NULL,
            duplicate INTEGER NOT NULL DEFAULT 0 CHECK(duplicate IN (0, 1)),
            dedupe_key TEXT NOT NULL UNIQUE,
            deliveries_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_predictions_location_time ON predictions(location_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_weather_location_time ON weather_history(location_id, observed_at DESC);
        CREATE INDEX IF NOT EXISTS idx_rainfall_location_date ON rainfall_history(location_id, record_date DESC);
        CREATE INDEX IF NOT EXISTS idx_river_location_time ON river_history(location_id, observed_at DESC);
        CREATE INDEX IF NOT EXISTS idx_alerts_location_time ON alerts(location_id, created_at DESC);
        """
    )
    prediction_columns = {row["name"] for row in db.execute("PRAGMA table_info(predictions)")}
    if "actual_outcome" not in prediction_columns:
        # Ground-truth outcomes are optional and are never inferred from model output.
        db.execute("ALTER TABLE predictions ADD COLUMN actual_outcome INTEGER CHECK(actual_outcome IN (0, 1))")


def upsert_location(
    db,
    *,
    location_id: str,
    name: str,
    river: str | None = None,
    basin: str | None = None,
    dhm_station: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    elevation_m: float | None = None,
    information: str | None = None,
) -> str:
    now = datetime.now(timezone.utc).isoformat()
    db.execute(
        """INSERT INTO locations
        (location_id,name,river,basin,dhm_station,latitude,longitude,elevation_m,information,created_at,updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(location_id) DO UPDATE SET
        name=CASE WHEN locations.location_id LIKE 'coordinates:%' THEN excluded.name ELSE locations.name END,
        river=COALESCE(excluded.river,locations.river),
        basin=COALESCE(excluded.basin,locations.basin), dhm_station=COALESCE(excluded.dhm_station,locations.dhm_station),
        latitude=COALESCE(excluded.latitude,locations.latitude), longitude=COALESCE(excluded.longitude,locations.longitude),
        elevation_m=COALESCE(excluded.elevation_m,locations.elevation_m),
        information=COALESCE(excluded.information,locations.information), updated_at=excluded.updated_at""",
        (str(location_id), name, river, basin, dhm_station, latitude, longitude, elevation_m, information, now, now),
    )
    return str(location_id)


def coordinate_location_id(latitude: float, longitude: float, db=None) -> str:
    """Return a known station ID near coordinates, or a stable coordinate ID."""
    if db is not None:
        candidate = db.execute(
            """SELECT location_id, ((latitude-?)*(latitude-?) + (longitude-?)*(longitude-?)) AS distance_sq
            FROM locations WHERE latitude IS NOT NULL AND longitude IS NOT NULL
            ORDER BY distance_sq LIMIT 1""",
            (latitude, latitude, longitude, longitude),
        ).fetchone()
        # Roughly 2.8 km, enough for provider coordinate snapping but avoids
        # attaching an observation to a different nearby station.
        if candidate is not None and candidate["distance_sq"] <= 0.000625:
            return str(candidate["location_id"])
    return f"coordinates:{latitude:.5f}:{longitude:.5f}"


def json_value(value: Any) -> str:
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json", by_alias=True)
    elif isinstance(value, (datetime, date)):
        value = value.isoformat()
    return json.dumps(value, default=str, separators=(",", ":"))


def get_connection():
    """Compatibility convenience for scripts that import this database module."""
    from .connection import get_connection as connect
    return connect()


def initialize_database() -> None:
    """Compatibility convenience; the connection module owns DATABASE_PATH."""
    from .connection import initialize_database as initialize
    initialize()

