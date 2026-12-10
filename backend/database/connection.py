import os
import sqlite3
from pathlib import Path
from .database import initialize_schema

DB_PATH = Path(os.getenv("DATABASE_PATH", Path(__file__).resolve().parents[2] / "data" / "floodwatch.sqlite3"))

def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def initialize_database():
    with get_connection() as connection:
        initialize_schema(connection)
        # Legacy tables remain available to older routes and are kept intact.
        connection.execute("CREATE TABLE IF NOT EXISTS prediction_history (id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, category TEXT NOT NULL, probability REAL NOT NULL, inputs_json TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS alert_history (id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, location TEXT NOT NULL, category TEXT NOT NULL, probability REAL NOT NULL, dedupe_key TEXT NOT NULL UNIQUE, payload_json TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS api_prediction_records (prediction_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, location TEXT, latitude REAL, longitude REAL, flood_probability REAL NOT NULL, flood_risk_level INTEGER NOT NULL, flood_outcome INTEGER NOT NULL, model TEXT NOT NULL, provenance_json TEXT NOT NULL, inputs_json TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS api_alert_records (alert_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, prediction_id TEXT, risk_level INTEGER NOT NULL, location TEXT NOT NULL, latitude REAL, longitude REAL, message TEXT NOT NULL, duplicate INTEGER NOT NULL DEFAULT 0, dedupe_key TEXT NOT NULL UNIQUE, deliveries_json TEXT NOT NULL)")
        # Additive, backward-compatible model metadata migrations; preserve all rows.
        for table in ("predictions", "api_prediction_records"):
            columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
            if "model_version" not in columns:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN model_version TEXT")
            if "risk_probabilities_json" not in columns:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN risk_probabilities_json TEXT")
            if "consistency_warning" not in columns:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN consistency_warning TEXT")
