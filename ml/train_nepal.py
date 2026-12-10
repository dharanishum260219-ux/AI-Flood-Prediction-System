"""Train on the Nepal weather CSV after verified binary event labels are added.

The source CSV has no flood-risk target. This script deliberately refuses to
derive one from weather thresholds. Add/merge a verified `flood_risk` column
(0/1) for a defined location and forecast horizon before training.
"""
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "raw" / "flood_data.csv"
MODEL_DIR = ROOT / "ml" / "models"
FEATURES = [
    "rain_mm",
    "temperature_mean_c",
    "relative_humidity_mean_pct",
    "river_discharge_m3s",
    "soil_moisture_0_100cm_m3m3",
]
TARGET = "flood_risk"


def train():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")
    df = pd.read_csv(DATA_PATH)
    required = FEATURES + [TARGET, "date"]
    missing = sorted(set(required) - set(df.columns))
    if missing:
        raise ValueError(
            "Cannot train a supervised flood-risk model. Missing columns: "
            + ", ".join(missing)
            + ". The supplied Nepal CSV has no verified flood_risk target. "
              "Merge verified event labels for a documented forecast horizon first."
        )

    for column in FEATURES + [TARGET]:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    df["date"] = pd.to_datetime(df["date"], errors="coerce", utc=True)
    df = df.dropna(subset=FEATURES + [TARGET, "date"]).copy()
    df = df[df[TARGET].isin([0, 1])].sort_values("date")
    if df[TARGET].nunique() != 2:
        raise ValueError("flood_risk must contain both verified classes 0 and 1.")

    # Hold out the latest 20% of dates to reduce temporal leakage.
    split_at = int(len(df) * 0.8)
    train_df, test_df = df.iloc[:split_at], df.iloc[split_at:]
    if train_df[TARGET].nunique() != 2 or test_df[TARGET].nunique() != 2:
        raise ValueError("Both classes must appear in the chronological train and test periods.")

    model = make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(n_estimators=200, random_state=42, class_weight="balanced", n_jobs=-1),
    )
    model.fit(train_df[FEATURES], train_df[TARGET].astype(int))
    predictions = model.predict(test_df[FEATURES])
    print("Accuracy:", accuracy_score(test_df[TARGET], predictions))
    print("Confusion matrix:\n", confusion_matrix(test_df[TARGET], predictions))
    print(classification_report(test_df[TARGET], predictions, zero_division=0))
    print(f"Chronological holdout: {test_df['date'].min()} through {test_df['date'].max()}")

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": FEATURES, "target": TARGET}, MODEL_DIR / "nepal_flood_model.joblib")
    (MODEL_DIR / "nepal_metrics.json").write_text(json.dumps({
        "dataset": "user-provided Nepal CSV",
        "rows_after_cleaning": len(df),
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "holdout_start": test_df["date"].min().isoformat(),
        "holdout_end": test_df["date"].max().isoformat(),
        "accuracy": accuracy_score(test_df[TARGET], predictions),
        "confusion_matrix": confusion_matrix(test_df[TARGET], predictions).tolist(),
        "warning": "Metrics are meaningful only if the target labels and forecast horizon are verified.",
    }, indent=2), encoding="utf-8")
    print("Saved Nepal dataset model and metrics.")


if __name__ == "__main__":
    train()
