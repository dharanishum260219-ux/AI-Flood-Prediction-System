from backend.database import connection


def test_sqlite_creates_six_history_tables():
    connection.initialize_database()
    with connection.get_connection() as db:
        names = {
            row["name"]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        prediction_columns = {
            row["name"] for row in db.execute("PRAGMA table_info(predictions)").fetchall()
        }
    assert {
        "locations", "predictions", "weather_history", "rainfall_history",
        "river_history", "alerts",
    } <= names
    assert "actual_outcome" in prediction_columns
