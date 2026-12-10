import pytest

from backend.database import connection


@pytest.fixture(autouse=True)
def isolate_sqlite_per_test(monkeypatch, tmp_path):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "floodwatch-test.sqlite3")
