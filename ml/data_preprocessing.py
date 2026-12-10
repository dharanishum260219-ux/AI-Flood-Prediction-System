"""Load the packaged synthetic example rows or a project CSV for experiments."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ["rainfall_24h_mm", "rainfall_72h_mm", "river_level_m", "river_level_change_m", "elevation_m", "slope_deg", "drainage_density"]

def load_dataset(path=None):
    path = Path(path) if path else ROOT / "data" / "raw" / "synthetic_demo.csv"
    frame = pd.read_csv(path)
    required = FEATURES + ["flood_event"]
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(f"Dataset is missing columns: {', '.join(missing)}")
    frame = frame[required].replace([float("inf"), -float("inf")], pd.NA).dropna()
    frame["flood_event"] = frame["flood_event"].astype(int)
    return frame

def prepare_xy(frame):
    return frame[FEATURES], frame["flood_event"]
