"""Train a three-class Random Forest from supplied provisional risk labels."""
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ["rain_mm", "temperature_mean_c", "relative_humidity_mean_pct", "river_discharge_m3s", "soil_moisture_0_100cm_m3m3"]
SPLIT = ROOT / "data" / "splits" / "flood_data_training.csv"
ARTIFACT = ROOT / "backend" / "models" / "flood_risk_level_random_forest.joblib"

def train_risk_model() -> Path:
    if not SPLIT.is_file():
        raise FileNotFoundError(f"Training split missing: {SPLIT}. Run python -m ml.split_nepal_data first.")
    frame = pd.read_csv(SPLIT)
    required = [*FEATURES, "Flood_Risk_Level"]
    missing = [name for name in required if name not in frame.columns]
    if missing:
        raise ValueError(f"Risk model training split is missing required columns: {', '.join(missing)}")
    X = frame[FEATURES].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(frame["Flood_Risk_Level"], errors="coerce")
    if X.isna().any().any() or y.isna().any() or not np.isfinite(X.to_numpy(dtype=float)).all():
        raise ValueError("Risk model training data contains missing or non-finite feature/label values.")
    if set(y.unique()) != {0, 1, 2}:
        raise ValueError("Risk model target must contain all supplied classes 0, 1, and 2.")
    model = RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42, n_jobs=-1)
    model.fit(X, y.astype(int))
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": FEATURES, "target": "Flood_Risk_Level", "classes": [0, 1, 2], "label_status": "provisional"}, ARTIFACT)
    return ARTIFACT

if __name__ == "__main__":
    print(f"Saved provisional three-class Random Forest to {train_risk_model()}")
