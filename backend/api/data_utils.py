"""Read-only access to the bundled observation dataset."""
from functools import lru_cache
from pathlib import Path
import pandas as pd

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "flood_data.csv"

@lru_cache(maxsize=1)
def observations():
    if not DATA_PATH.is_file():
        return pd.DataFrame()
    frame = pd.read_csv(DATA_PATH)
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce", utc=True)
    return frame.dropna(subset=["date", "location"])
