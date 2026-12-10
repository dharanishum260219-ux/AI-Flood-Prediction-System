"""Train and evaluate a Random Forest using the chronological flood data splits.

Run from the project root after preprocessing and splitting:

    python -m backend.preprocess
    python -m ml.split_nepal_data
    python -m backend.train_model

The source has river discharge, not river level. Discharge is used under its
own name as the fifth measured feature; it is never relabeled as river level.
All labels in the supplied dataset are provisional.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from ml.split_nepal_data import split_dataset

ROOT = Path(__file__).resolve().parents[1]
SPLIT_DIR = ROOT / "data" / "splits"
MODEL_DIR = ROOT / "backend" / "models"
FEATURES = [
    "rain_mm",
    "temperature_mean_c",
    "relative_humidity_mean_pct",
    "river_discharge_m3s",
    "soil_moisture_0_100cm_m3m3",
]
TARGET = "Flood_Outcome"
SPLIT_FILES = {
    "train": SPLIT_DIR / "flood_data_training.csv",
    "validation": SPLIT_DIR / "flood_data_validation.csv",
    "test": SPLIT_DIR / "flood_data_testing.csv",
}


def _load_split(name: str, path: Path) -> tuple[pd.DataFrame, pd.Series, pd.Series, pd.Series]:
    if not path.exists():
        raise FileNotFoundError(
            f"Missing chronological {name} split: {path}. "
            "Run `python -m ml.split_nepal_data` first."
        )
    frame = pd.read_csv(path)
    required = [*FEATURES, TARGET, "date", "location"]
    missing_columns = [column for column in required if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"{name} split is missing columns: {', '.join(missing_columns)}")

    dates = pd.to_datetime(frame["date"], errors="coerce", utc=True)
    if dates.isna().any() or frame["location"].isna().any():
        raise ValueError(f"{name} split has missing or invalid date/location keys.")
    if frame.assign(_date=dates).duplicated(["_date", "location"]).any():
        raise ValueError(f"{name} split has repeated date/location records.")

    x = frame[FEATURES].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(frame[TARGET], errors="coerce")
    if x.isna().any().any() or y.isna().any():
        raise ValueError(
            f"{name} split contains missing or non-numeric model values. "
            "No measurements are imputed by this training script."
        )
    if not np.isfinite(x.to_numpy(dtype=float)).all():
        raise ValueError(f"{name} split contains infinite feature values.")
    if not y.isin([0, 1]).all():
        raise ValueError(f"{name} target must contain only 0 and 1.")
    if y.nunique() != 2:
        raise ValueError(f"Both flood classes must occur in the {name} split.")
    return x, y.astype(int), dates, frame["location"].astype(str)


def _classification_metrics(y_true: pd.Series, probabilities: np.ndarray, threshold: float) -> dict[str, Any]:
    predictions = (probabilities >= threshold).astype(int)
    has_positive = bool((y_true == 1).any())
    has_both_classes = y_true.nunique() == 2
    has_predicted_positive = bool((predictions == 1).any())
    return {
        "rows": int(len(y_true)),
        "flood_cases": int((y_true == 1).sum()),
        "non_flood_cases": int((y_true == 0).sum()),
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predictions)) if has_both_classes else None,
        "precision": float(precision_score(y_true, predictions, zero_division=0)) if has_predicted_positive else None,
        "recall": float(recall_score(y_true, predictions, zero_division=0)) if has_positive else None,
        "f1": float(f1_score(y_true, predictions, zero_division=0)) if has_positive or has_predicted_positive else None,
        "average_precision": float(average_precision_score(y_true, probabilities)) if has_positive else None,
        "roc_auc": float(roc_auc_score(y_true, probabilities)) if has_both_classes else None,
        "confusion_matrix_labels_0_1": confusion_matrix(y_true, predictions, labels=[0, 1]).tolist(),
    }


def _season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"


def _metrics_by_group(
    evaluation: pd.DataFrame,
    group_column: str,
    threshold: float,
) -> dict[str, dict[str, Any]]:
    grouped_metrics = {}
    for group, rows in evaluation.groupby(group_column, sort=True):
        grouped_metrics[str(group)] = _classification_metrics(
            rows["actual"], rows["probability"].to_numpy(), threshold
        )
    return grouped_metrics


def _recall_spread(group_metrics: dict[str, dict[str, Any]]) -> dict[str, Any]:
    recalls = [
        metrics["recall"]
        for metrics in group_metrics.values()
        if metrics["flood_cases"] > 0
    ]
    if not recalls:
        return {"groups_with_flood_cases": 0, "minimum": None, "maximum": None, "range": None}
    return {
        "groups_with_flood_cases": len(recalls),
        "minimum": float(min(recalls)),
        "maximum": float(max(recalls)),
        "range": float(max(recalls) - min(recalls)),
    }


def train_model() -> dict[str, Any]:
    # Recreate the chronological splits from the current cleaned dataset so
    # training never silently uses stale partitions.
    split_dataset()
    splits = {name: _load_split(name, path) for name, path in SPLIT_FILES.items()}
    date_sets = {name: set(dates) for name, (_, _, dates, _) in splits.items()}
    if date_sets["train"] & date_sets["validation"] or date_sets["train"] & date_sets["test"] or date_sets["validation"] & date_sets["test"]:
        raise ValueError("Chronological splits share dates; regenerate them before training.")
    if not (
        max(date_sets["train"]) < min(date_sets["validation"])
        and max(date_sets["validation"]) < min(date_sets["test"])
    ):
        raise ValueError("Training, validation, and test dates are not strictly chronological.")

    x_train, y_train, train_dates, _ = splits["train"]
    x_validation, y_validation, validation_dates, _ = splits["validation"]
    x_test, y_test, test_dates, test_locations = splits["test"]

    # Tune only on validation average precision. The test data remains unseen
    # until the selected model and its decision threshold are finalized.
    parameter_grid = product(
        [200, 400],
        [None, 16],
        [1, 5],
    )
    best_model = None
    best_params = None
    best_validation_ap = -1.0
    best_validation_probabilities = None
    for n_estimators, max_depth, min_samples_leaf in parameter_grid:
        params = {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "min_samples_leaf": min_samples_leaf,
            "class_weight": "balanced",
            "random_state": 42,
            "n_jobs": -1,
        }
        candidate = RandomForestClassifier(**params)
        candidate.fit(x_train, y_train)
        probabilities = candidate.predict_proba(x_validation)[:, 1]
        validation_ap = average_precision_score(y_validation, probabilities)
        if validation_ap > best_validation_ap:
            best_model = candidate
            best_params = params
            best_validation_ap = float(validation_ap)
            best_validation_probabilities = probabilities

    assert best_model is not None and best_params is not None and best_validation_probabilities is not None

    # Select an operating threshold from validation F1; do not use test labels
    # to select hyperparameters or the threshold.
    precision, recall, thresholds = precision_recall_curve(y_validation, best_validation_probabilities)
    f1_values = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    selected_threshold = float(thresholds[int(np.argmax(f1_values))])

    test_probabilities = best_model.predict_proba(x_test)[:, 1]
    validation_metrics = _classification_metrics(
        y_validation, best_validation_probabilities, selected_threshold
    )
    test_metrics = _classification_metrics(y_test, test_probabilities, selected_threshold)
    test_evaluation = pd.DataFrame({
        "date": test_dates.reset_index(drop=True),
        "location": test_locations.reset_index(drop=True),
        "actual": y_test.reset_index(drop=True),
        "probability": test_probabilities,
    })
    test_evaluation["season"] = test_evaluation["date"].dt.month.map(_season)
    location_metrics = _metrics_by_group(test_evaluation, "location", selected_threshold)
    seasonal_metrics = _metrics_by_group(test_evaluation, "season", selected_threshold)
    expected_seasons = {
        "winter": [12, 1, 2],
        "spring": [3, 4, 5],
        "summer": [6, 7, 8],
        "autumn": [9, 10, 11],
    }
    test_months = sorted(test_evaluation["date"].dt.month.unique().tolist())
    seasonal_coverage = {
        season: {
            "months_present": [month for month in months if month in test_months],
            "months_missing": [month for month in months if month not in test_months],
            "complete_season_coverage": all(month in test_months for month in months),
        }
        for season, months in expected_seasons.items()
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODEL_DIR / "flood_random_forest.joblib"
    metrics_path = MODEL_DIR / "flood_random_forest_metrics.json"
    bundle = {
        "model": best_model,
        "features": FEATURES,
        "target": TARGET,
        "positive_class": 1,
        "decision_threshold": selected_threshold,
        "warning": "Dataset labels are provisional; this model is for demonstration, not real flood forecasting.",
    }
    joblib.dump(bundle, model_path)

    metrics = {
        "algorithm": "RandomForestClassifier",
        "source": "chronological data/splits CSV files",
        "features": FEATURES,
        "target": TARGET,
        "river_feature_note": "river_discharge_m3s is measured discharge; no River_Level column is present.",
        "label_status": "provisional",
        "tuning_metric": "validation average precision",
        "best_parameters": best_params,
        "best_validation_average_precision": best_validation_ap,
        "validation": {
            **validation_metrics,
            "start_date": validation_dates.min().isoformat(),
            "end_date": validation_dates.max().isoformat(),
            "rows": len(y_validation),
        },
        "test": {
            **test_metrics,
            "start_date": test_dates.min().isoformat(),
            "end_date": test_dates.max().isoformat(),
            "rows": len(y_test),
        },
        "test_by_location": location_metrics,
        "test_by_season": {
            "season_definition": "Northern hemisphere calendar seasons: winter Dec-Feb, spring Mar-May, summer Jun-Aug, autumn Sep-Nov.",
            "months_present_in_test": test_months,
            "coverage": seasonal_coverage,
            "metrics": seasonal_metrics,
        },
        "flood_recall_consistency": {
            "by_location": _recall_spread(location_metrics),
            "by_season": _recall_spread(seasonal_metrics),
            "note": "Recall ranges summarize the held-out test groups; groups with no flood cases are excluded.",
        },
        "training": {
            "rows": len(y_train),
            "start_date": train_dates.min().isoformat(),
            "end_date": train_dates.max().isoformat(),
        },
        "model_file": str(model_path.relative_to(ROOT)),
        "warning": "Metrics are based on provisional labels and are not evidence of real-world flood forecast skill.",
    }
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    train_model()
