"""Train and evaluate binary and multiclass XGBoost models on chronological splits.

Run from the repository root with python -m backend.train_model. The source
labels are provisional and their provenance and forecast horizon are unknown.
No labels are created or changed by this script.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import xgboost
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

RAW_DATA = ROOT / "data" / "raw" / "flood_data.csv"
SPLIT_DIR = ROOT / "data" / "splits"
MODEL_DIR = ROOT / "backend" / "models"
EVALUATION_DIR = MODEL_DIR / "evaluation"
AUDIT_PATH = ROOT / "data" / "processed" / "xgboost_dataset_audit.json"
METADATA_PATH = MODEL_DIR / "model_metadata.json"
METRICS_PATH = MODEL_DIR / "evaluation_metrics.json"
COMPARISON_PATH = MODEL_DIR / "model_comparison.json"

FEATURES = [
    "rain_mm",
    "temperature_mean_c",
    "relative_humidity_mean_pct",
    "river_discharge_m3s",
    "soil_moisture_0_100cm_m3m3",
]
TARGETS = {
    "binary": {"column": "Flood_Outcome", "classes": [0, 1]},
    "risk": {"column": "Flood_Risk_Level", "classes": [0, 1, 2]},
}
TARGET_COLUMNS = [item["column"] for item in TARGETS.values()]
SPLIT_FILES = {
    "train": SPLIT_DIR / "flood_data_training.csv",
    "validation": SPLIT_DIR / "flood_data_validation.csv",
    "test": SPLIT_DIR / "flood_data_testing.csv",
}
RISK_NAMES = {0: "Low Risk", 1: "Medium Risk", 2: "High Risk"}
FEATURE_INFO = {
    "rain_mm": {"type": "number", "unit": "mm", "source": "daily rainfall"},
    "temperature_mean_c": {"type": "number", "unit": "degC", "source": "daily mean temperature"},
    "relative_humidity_mean_pct": {"type": "number", "unit": "percent", "source": "daily mean relative humidity"},
    "river_discharge_m3s": {"type": "number", "unit": "m3/s", "source": "river discharge; not water level"},
    "soil_moisture_0_100cm_m3m3": {"type": "number", "unit": "m3/m3", "source": "soil moisture at 0-100 cm"},
}
PARAMETER_CANDIDATES = [
    {"n_estimators": 120, "max_depth": 3, "learning_rate": 0.08, "min_child_weight": 3, "subsample": 0.9, "colsample_bytree": 0.9, "gamma": 0.0, "reg_alpha": 0.0, "reg_lambda": 1.0},
    {"n_estimators": 180, "max_depth": 4, "learning_rate": 0.05, "min_child_weight": 5, "subsample": 0.85, "colsample_bytree": 0.9, "gamma": 0.1, "reg_alpha": 0.0, "reg_lambda": 1.5},
    {"n_estimators": 220, "max_depth": 5, "learning_rate": 0.04, "min_child_weight": 5, "subsample": 0.85, "colsample_bytree": 0.85, "gamma": 0.1, "reg_alpha": 0.05, "reg_lambda": 2.0},
]
N_JOBS = max(1, min(4, (os.cpu_count() or 2) // 2))
RANDOM_STATE = 42


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if pd.isna(value):
        return None
    return value


def _load_split(name: str, path: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing {name} split: {path}")
    frame = pd.read_csv(path)
    required = [*FEATURES, TARGETS["binary"]["column"], "date", "location"]
    required.extend(column for column in TARGET_COLUMNS if column in frame.columns)
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"{name} split is missing required columns: {', '.join(missing)}")
    dates = pd.to_datetime(frame["date"], errors="coerce", utc=True)
    if dates.isna().any() or frame["location"].isna().any():
        raise ValueError(f"{name} split has invalid dates or missing location keys.")
    if frame.assign(_parsed_date=dates).duplicated(["_parsed_date", "location"]).any():
        raise ValueError(f"{name} split repeats a date/location record.")
    X = frame[FEATURES].apply(pd.to_numeric, errors="coerce")
    if X.isna().any().any() or not np.isfinite(X.to_numpy(dtype=float)).all():
        raise ValueError(f"{name} split contains missing or non-numeric model inputs or infinite values.")
    labels = {}
    for key, spec in TARGETS.items():
        if spec["column"] not in frame.columns:
            continue
        y = pd.to_numeric(frame[spec["column"]], errors="coerce")
        if y.isna().any() or not y.isin(spec["classes"]).all():
                allowed = "0 and 1" if key == "binary" else "0, 1, and 2"
                raise ValueError(f"{name} target {spec['column']} must contain only {allowed}; missing and invalid values are rejected.")
        if set(y.unique()) != set(spec["classes"]):
            raise ValueError(f"{name} target {spec['column']} must contain classes {spec['classes']}.")
        labels[key] = y.astype(int).reset_index(drop=True)
    frame = frame.reset_index(drop=True)
    frame["date"] = dates.reset_index(drop=True)
    return frame, X.reset_index(drop=True), labels


def _audit_dataset(raw: pd.DataFrame, splits: dict[str, tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]]) -> dict[str, Any]:
    required = [*FEATURES, *TARGET_COLUMNS, "date", "location", "latitude", "longitude"]
    missing = [column for column in required if column not in raw.columns]
    if missing:
        raise ValueError(f"Raw dataset is missing required fields: {', '.join(missing)}")
    parsed_dates = pd.to_datetime(raw["date"], errors="coerce", utc=True)
    duplicate_keys = int(raw.assign(_parsed_date=parsed_dates).duplicated(["_parsed_date", "location"]).sum())
    if parsed_dates.isna().any() or raw["location"].isna().any() or duplicate_keys:
        raise ValueError("Raw dataset has invalid date/location keys or duplicate date/location rows.")

    features = raw[FEATURES].apply(pd.to_numeric, errors="coerce")
    if features.isna().any().any() or not np.isfinite(features.to_numpy(dtype=float)).all():
        raise ValueError("Raw dataset contains missing, nonnumeric, or infinite model features.")

    ranges = {}
    for column in FEATURES:
        numeric = pd.to_numeric(raw[column], errors="coerce")
        ranges[column] = {"min": float(numeric.min()), "max": float(numeric.max())}
    for column, low, high in [
        ("rain_mm", 0, 2000), ("temperature_mean_c", -60, 60),
        ("relative_humidity_mean_pct", 0, 100), ("river_discharge_m3s", 0, 1_000_000),
        ("soil_moisture_0_100cm_m3m3", 0, 1),
    ]:
        if not pd.to_numeric(raw[column], errors="coerce").between(low, high).all():
            raise ValueError(f"Raw feature {column} has values outside expected units/range [{low}, {high}].")

    coordinate_counts = raw.groupby("location")[["latitude", "longitude"]].nunique()
    coordinates_consistent = bool((coordinate_counts <= 1).all().all())
    if not coordinates_consistent:
        raise ValueError("Coordinates change within a location; check station-to-observation alignment.")
    if not raw["latitude"].between(26, 31).all() or not raw["longitude"].between(80, 89).all():
        raise ValueError("Coordinates fall outside the expected Nepal study-area bounds.")

    risk_counts = raw["Flood_Risk_Level"].value_counts().sort_index().to_dict()
    outcome_counts = raw["Flood_Outcome"].value_counts().sort_index().to_dict()
    cross_tab = pd.crosstab(raw["Flood_Outcome"], raw["Flood_Risk_Level"]).reindex(
        index=[0, 1], columns=[0, 1, 2], fill_value=0
    )
    label_relationship = bool((raw["Flood_Outcome"].astype(int) == (raw["Flood_Risk_Level"].astype(int) == 2).astype(int)).all())
    known = set(FEATURES + TARGET_COLUMNS + ["date", "location"])
    other_columns = [column for column in raw.columns if column not in known]
    split_rows = sum(len(item[0]) for item in splits.values())
    split_dates = {
        name: {
            "start": frame["date"].min().isoformat(),
            "end": frame["date"].max().isoformat(),
            "rows": len(frame),
        }
        for name, (frame, _, _) in splits.items()
    }
    return {
        "dataset": str(RAW_DATA.relative_to(ROOT)),
        "rows": int(len(raw)),
        "columns": raw.columns.tolist(),
        "missing_values_total": int(raw.isna().sum().sum()),
        "duplicate_rows": int(raw.duplicated().sum()),
        "duplicate_date_location_rows": duplicate_keys,
        "date_range_utc": {"start": parsed_dates.min().isoformat(), "end": parsed_dates.max().isoformat()},
        "unique_locations": int(raw["location"].nunique()),
        "coordinate_bounds": {
            "latitude": [float(raw["latitude"].min()), float(raw["latitude"].max())],
            "longitude": [float(raw["longitude"].min()), float(raw["longitude"].max())],
            "coordinates_constant_per_location": coordinates_consistent,
        },
        "numeric_feature_ranges": ranges,
        "features_used_in_order": FEATURES,
        "other_columns_excluded_from_model": other_columns,
        "preprocessing": "Numeric validation only; no imputation, scaling, encoding, or label modification. Date, location, coordinates, station metadata, and both targets are excluded from model features.",
        "label_origin": "Not documented in the CSV or repository metadata; labels are provisional and must not be interpreted as verified flood observations.",
        "label_relationship": {
            "Flood_Outcome_equals_Flood_Risk_Level_is_2_for_every_row": label_relationship,
            "cross_tab_rows_outcome_0_1_columns_risk_0_1_2": cross_tab.values.tolist(),
            "interpretation": "High Risk is exactly equivalent to Flood_Outcome=1 in this dataset. The Low/Medium distinction and event definition are undocumented; the targets are not independent ground truth.",
        },
        "target_counts": {
            "Flood_Outcome": {str(k): int(v) for k, v in outcome_counts.items()},
            "Flood_Risk_Level": {str(k): int(v) for k, v in risk_counts.items()},
        },
        "target_shares": {
            "Flood_Outcome": {str(k): float(v / len(raw)) for k, v in outcome_counts.items()},
            "Flood_Risk_Level": {str(k): float(v / len(raw)) for k, v in risk_counts.items()},
        },
        "chronological_splits": split_dates,
        "split_rows_equal_raw_rows": split_rows == len(raw),
        "random_state": RANDOM_STATE,
        "warning": "Evaluation measures agreement with provisional labels, not real-world flood forecasting performance.",
    }


def _new_model(target: str, parameters: dict[str, Any], y_train: pd.Series) -> XGBClassifier:
    common = {
        **parameters,
        "tree_method": "hist",
        "n_jobs": N_JOBS,
        "random_state": RANDOM_STATE,
        "verbosity": 0,
    }
    if target == "binary":
        positives = int((y_train == 1).sum())
        negatives = int((y_train == 0).sum())
        return XGBClassifier(
            **common, objective="binary:logistic", eval_metric="aucpr",
            scale_pos_weight=negatives / max(positives, 1),
        )
    return XGBClassifier(
        **common, objective="multi:softprob", num_class=3, eval_metric="mlogloss",
    )


def _cv_score(target: str, y_true: pd.Series, probabilities: np.ndarray) -> tuple[float, dict[str, float]]:
    if target == "binary":
        score = float(average_precision_score(y_true, probabilities[:, 1]))
        return score, {"average_precision": score}
    predicted = probabilities.argmax(axis=1)
    macro_f1 = float(f1_score(y_true, predicted, average="macro", zero_division=0))
    high_recall = float(recall_score(y_true == 2, predicted == 2, zero_division=0))
    score = 0.5 * macro_f1 + 0.5 * high_recall
    return score, {"macro_f1": macro_f1, "high_risk_recall": high_recall, "selection_score": score}


def _time_series_cv(target: str, frame: pd.DataFrame, X: pd.DataFrame, y: pd.Series) -> dict[str, Any]:
    unique_dates = np.array(sorted(frame["date"].unique()))
    splitter = TimeSeriesSplit(n_splits=3)
    candidate_results = []
    for candidate_index, params in enumerate(PARAMETER_CANDIDATES):
        fold_scores = []
        for fold_index, (train_date_idx, valid_date_idx) in enumerate(splitter.split(unique_dates), start=1):
            train_dates = unique_dates[train_date_idx]
            valid_dates = unique_dates[valid_date_idx]
            train_mask = frame["date"].isin(train_dates).to_numpy()
            valid_mask = frame["date"].isin(valid_dates).to_numpy()
            y_train = y.loc[train_mask].reset_index(drop=True)
            y_valid = y.loc[valid_mask].reset_index(drop=True)
            if set(y_train.unique()) != set(TARGETS[target]["classes"]):
                raise ValueError(f"CV fold {fold_index} lacks classes for {TARGETS[target]['column']}.")
            model = _new_model(target, params, y_train)
            fit_options = {}
            if target == "risk":
                fit_options["sample_weight"] = compute_sample_weight("balanced", y_train)
            model.fit(X.loc[train_mask].reset_index(drop=True), y_train, **fit_options)
            probabilities = model.predict_proba(X.loc[valid_mask].reset_index(drop=True))
            score, details = _cv_score(target, y_valid, probabilities)
            fold_scores.append({
                "fold": fold_index,
                "train_date_range": [pd.Timestamp(train_dates[0]).isoformat(), pd.Timestamp(train_dates[-1]).isoformat()],
                "validation_date_range": [pd.Timestamp(valid_dates[0]).isoformat(), pd.Timestamp(valid_dates[-1]).isoformat()],
                **details,
            })
        candidate_results.append({
            "candidate": candidate_index + 1,
            "parameters": params,
            "fold_scores": fold_scores,
            "mean_selection_score": float(np.mean([fold.get("selection_score", fold.get("average_precision")) for fold in fold_scores])),
        })
    best = max(candidate_results, key=lambda result: result["mean_selection_score"])
    return {"method": "3-fold expanding-window TimeSeriesSplit by unique date; locations on a date stay together.", "metric": "average precision" if target == "binary" else "equal-weight mean of macro F1 and High Risk recall", "candidates": candidate_results, "selected_candidate": best["candidate"], "selected_parameters": best["parameters"], "selected_mean_score": best["mean_selection_score"]}


def _binary_metrics(y_true: pd.Series, probabilities: np.ndarray, threshold: float) -> dict[str, Any]:
    predicted = (probabilities[:, 1] >= threshold).astype(int)
    return {
        "rows": int(len(y_true)),
        "class_counts": {str(int(k)): int(v) for k, v in y_true.value_counts().sort_index().items()},
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y_true, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predicted)),
        "precision": float(precision_score(y_true, predicted, zero_division=0)),
        "recall": float(recall_score(y_true, predicted, zero_division=0)),
        "f1": float(f1_score(y_true, predicted, zero_division=0)),
        "average_precision_pr_auc": float(average_precision_score(y_true, probabilities[:, 1])),
        "roc_auc": float(roc_auc_score(y_true, probabilities[:, 1])),
        "classification_report": classification_report(y_true, predicted, labels=[0, 1], target_names=["No Flood", "Flood"], output_dict=True, zero_division=0),
        "confusion_matrix_labels_0_1": confusion_matrix(y_true, predicted, labels=[0, 1]).tolist(),
    }


def _risk_metrics(y_true: pd.Series, probabilities: np.ndarray) -> dict[str, Any]:
    predicted = probabilities.argmax(axis=1)
    report = classification_report(y_true, predicted, labels=[0, 1, 2], target_names=[RISK_NAMES[i] for i in range(3)], output_dict=True, zero_division=0)
    return {
        "rows": int(len(y_true)),
        "class_counts": {str(int(k)): int(v) for k, v in y_true.value_counts().sort_index().items()},
        "accuracy": float(accuracy_score(y_true, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, predicted)),
        "macro_f1": float(f1_score(y_true, predicted, labels=[0, 1, 2], average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, predicted, labels=[0, 1, 2], average="weighted", zero_division=0)),
        "per_class": {RISK_NAMES[i]: report[RISK_NAMES[i]] for i in range(3)},
        "high_risk_recall": float(report["High Risk"]["recall"]),
        "classification_report": report,
        "confusion_matrix_labels_0_1_2": confusion_matrix(y_true, predicted, labels=[0, 1, 2]).tolist(),
    }


def _select_binary_threshold(y_true: pd.Series, probabilities: np.ndarray) -> float:
    precision, recall, thresholds = precision_recall_curve(y_true, probabilities[:, 1])
    if len(thresholds) == 0:
        return 0.5
    f2 = 5 * precision[:-1] * recall[:-1] / np.maximum(4 * precision[:-1] + recall[:-1], 1e-12)
    return float(thresholds[int(np.argmax(f2))])


def _save_plots(models: dict[str, XGBClassifier], y_test: dict[str, pd.Series], probabilities: dict[str, np.ndarray], metrics: dict[str, Any]) -> list[str]:
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    outputs = []
    for key, labels in [("binary", ["No Flood", "Flood"]), ("risk", [RISK_NAMES[i] for i in range(3)])]:
        matrix_key = "confusion_matrix_labels_0_1" if key == "binary" else "confusion_matrix_labels_0_1_2"
        matrix = np.asarray(metrics[key]["test"][matrix_key])
        figure, axis = plt.subplots(figsize=(6, 5))
        sns.heatmap(matrix, annot=True, fmt="d", cmap="Blues", xticklabels=labels, yticklabels=labels, ax=axis)
        axis.set(title=f"XGBoost {key} test confusion matrix", xlabel="Predicted", ylabel="Actual")
        figure.tight_layout()
        path = EVALUATION_DIR / f"xgboost_{key}_confusion_matrix.png"
        figure.savefig(path, dpi=160)
        plt.close(figure)
        outputs.append(str(path.relative_to(ROOT)))

        importance = models[key].feature_importances_
        order = np.argsort(importance)
        figure, axis = plt.subplots(figsize=(8, 4.5))
        axis.barh(np.asarray(FEATURES)[order], importance[order], color="#3c846d")
        axis.set(title=f"XGBoost {key} feature importance", xlabel="Gain-based relative importance")
        figure.tight_layout()
        path = EVALUATION_DIR / f"xgboost_{key}_feature_importance.png"
        figure.savefig(path, dpi=160)
        plt.close(figure)
        outputs.append(str(path.relative_to(ROOT)))

    from sklearn.metrics import PrecisionRecallDisplay, RocCurveDisplay
    figure, axis = plt.subplots(figsize=(6, 5))
    RocCurveDisplay.from_predictions(y_test["binary"], probabilities["binary"][:, 1], ax=axis, name="XGBoost")
    axis.set_title("XGBoost binary ROC curve (chronological test)")
    figure.tight_layout()
    path = EVALUATION_DIR / "xgboost_binary_roc.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    outputs.append(str(path.relative_to(ROOT)))

    figure, axis = plt.subplots(figsize=(6, 5))
    PrecisionRecallDisplay.from_predictions(y_test["binary"], probabilities["binary"][:, 1], ax=axis, name="XGBoost")
    axis.set_title("XGBoost binary precision-recall curve (chronological test)")
    figure.tight_layout()
    path = EVALUATION_DIR / "xgboost_binary_precision_recall.png"
    figure.savefig(path, dpi=160)
    plt.close(figure)
    outputs.append(str(path.relative_to(ROOT)))
    return outputs


def train_models() -> dict[str, Any]:
    if not RAW_DATA.is_file():
        raise FileNotFoundError(f"Dataset not found: {RAW_DATA}")
    raw = pd.read_csv(RAW_DATA)
    loaded = {name: _load_split(name, path) for name, path in SPLIT_FILES.items()}
    date_sets = {name: set(frame["date"]) for name, (frame, _, _) in loaded.items()}
    if any(date_sets[a] & date_sets[b] for a, b in [("train", "validation"), ("train", "test"), ("validation", "test")]):
        raise ValueError("Chronological split dates overlap.")
    if not (max(date_sets["train"]) < min(date_sets["validation"]) and max(date_sets["validation"]) < min(date_sets["test"])):
        raise ValueError("Splits must be strictly chronological.")
    if sum(len(item[0]) for item in loaded.values()) != len(raw):
        raise ValueError("Chronological split rows do not cover the raw dataset exactly.")
    audit = _audit_dataset(raw, loaded)
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_PATH.write_text(json.dumps(_json_safe(audit), indent=2), encoding="utf-8")

    frames = {name: item[0] for name, item in loaded.items()}
    features = {name: item[1] for name, item in loaded.items()}
    labels = {name: item[2] for name, item in loaded.items()}
    binary_cv = _time_series_cv("binary", frames["train"], features["train"], labels["train"]["binary"])
    risk_cv = _time_series_cv("risk", frames["train"], features["train"], labels["train"]["risk"])

    models: dict[str, XGBClassifier] = {}
    probabilities: dict[str, dict[str, np.ndarray]] = {}
    metrics: dict[str, Any] = {}
    selected_cv = {"binary": binary_cv, "risk": risk_cv}

    for key in ("binary", "risk"):
        train_y = labels["train"][key]
        validation_y = labels["validation"][key]
        test_y = labels["test"][key]
        cv = selected_cv[key]
        model = _new_model(key, cv["selected_parameters"], train_y)
        model.set_params(early_stopping_rounds=25)
        fit_options = {"eval_set": [(features["validation"], validation_y)], "verbose": False}
        if key == "risk":
            fit_options["sample_weight"] = compute_sample_weight("balanced", train_y)
        model.fit(features["train"], train_y, **fit_options)
        models[key] = model
        probabilities[key] = {
            "validation": model.predict_proba(features["validation"]),
            "test": model.predict_proba(features["test"]),
        }

    threshold = _select_binary_threshold(labels["validation"]["binary"], probabilities["binary"]["validation"])
    metrics["binary"] = {
        "target": TARGETS["binary"]["column"],
        "decision_threshold": threshold,
        "cv": binary_cv,
        "validation": _binary_metrics(labels["validation"]["binary"], probabilities["binary"]["validation"], threshold),
        "test": _binary_metrics(labels["test"]["binary"], probabilities["binary"]["test"], threshold),
        "early_stopping_best_iteration": int(models["binary"].best_iteration),
        "class_imbalance_strategy": "scale_pos_weight calculated from each training fold; threshold selected on validation by F2 to favor Flood recall.",
    }
    metrics["risk"] = {
        "target": TARGETS["risk"]["column"],
        "class_mapping": {str(key): value for key, value in RISK_NAMES.items()},
        "cv": risk_cv,
        "validation": _risk_metrics(labels["validation"]["risk"], probabilities["risk"]["validation"]),
        "test": _risk_metrics(labels["test"]["risk"], probabilities["risk"]["test"]),
        "early_stopping_best_iteration": int(models["risk"].best_iteration),
        "class_imbalance_strategy": "balanced per-row sample weights computed from each training fold.",
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model_paths = {
        "binary": MODEL_DIR / "xgboost_flood_binary.json",
        "risk": MODEL_DIR / "xgboost_flood_risk.json",
    }
    for key, path in model_paths.items():
        models[key].save_model(path)

    trained_at = datetime.now(timezone.utc).isoformat()
    model_version = "xgboost-1.0.0"
    metadata = {
        "model_name": "XGBoost",
        "model_version": model_version,
        "trained_at": trained_at,
        "xgboost_version": xgboost.__version__,
        "random_state": RANDOM_STATE,
        "training_data": str(RAW_DATA.relative_to(ROOT)),
        "data_split_method": "Existing chronological 70/15/15 date-grouped splits; no shuffling.",
        "feature_order": FEATURES,
        "feature_metadata": FEATURE_INFO,
        "preprocessing": "Numeric identity transform; no encoder, imputer, or scaler. Inputs are validated and passed in this exact order.",
        "label_status": "provisional; source and forecast horizon undocumented",
        "label_relationship": audit["label_relationship"],
        "models": {
            "binary": {
                "artifact": str(model_paths["binary"].relative_to(ROOT)),
                "target": TARGETS["binary"]["column"],
                "classes": [0, 1],
                "class_mapping": {"0": "No Flood", "1": "Flood"},
                "decision_threshold": threshold,
                "best_parameters": binary_cv["selected_parameters"],
            },
            "risk": {
                "artifact": str(model_paths["risk"].relative_to(ROOT)),
                "target": TARGETS["risk"]["column"],
                "classes": [0, 1, 2],
                "class_mapping": {str(key): value for key, value in RISK_NAMES.items()},
                "best_parameters": risk_cv["selected_parameters"],
            },
        },
        "warning": "Predictions reproduce provisional labels and are not validated flood forecasts or government warnings.",
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    metrics_document = {
        "model_name": "XGBoost",
        "model_version": model_version,
        "trained_at": trained_at,
        "dataset_audit": str(AUDIT_PATH.relative_to(ROOT)),
        "split_method": metadata["data_split_method"],
        "selected_features_in_order": FEATURES,
        "selected_parameters": {"binary": binary_cv["selected_parameters"], "risk": risk_cv["selected_parameters"]},
        "validation": {"binary": metrics["binary"]["validation"], "risk": metrics["risk"]["validation"]},
        "test": {"binary": metrics["binary"]["test"], "risk": metrics["risk"]["test"]},
        "cross_validation": {"binary": binary_cv, "risk": risk_cv},
        "threshold_selection": "Binary threshold selected on validation by F2; test data was not used for tuning or threshold selection.",
        "warning": metadata["warning"],
    }
    metrics_document["plots"] = _save_plots(models, labels["test"], {key: probabilities[key]["test"] for key in models}, metrics)
    METRICS_PATH.write_text(json.dumps(_json_safe(metrics_document), indent=2), encoding="utf-8")

    baseline_path = MODEL_DIR / "flood_random_forest_metrics.json"
    comparison = {
        "comparison_note": "Binary results use the same chronological validation/test split. The existing Random Forest test metrics are retained as a historical baseline; these labels remain provisional.",
        "xgboost": {"binary_test": metrics["binary"]["test"], "risk_test": metrics["risk"]["test"]},
    }
    if baseline_path.is_file():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        comparison["previous_binary_model"] = {
            "algorithm": baseline.get("algorithm"),
            "test": baseline.get("test"),
            "best_parameters": baseline.get("best_parameters"),
            "label_status": baseline.get("label_status"),
        }
        comparison["binary_metric_comparison"] = {
            "random_forest": baseline.get("test"),
            "xgboost": metrics["binary"]["test"],
            "note": "Both were evaluated on the same chronological held-out test rows. Their thresholds were selected using their respective validation procedures.",
        }
    COMPARISON_PATH.write_text(json.dumps(_json_safe(comparison), indent=2), encoding="utf-8")

    print(json.dumps({
        "model_files": [str(path.relative_to(ROOT)) for path in model_paths.values()],
        "metadata": str(METADATA_PATH.relative_to(ROOT)),
        "metrics": str(METRICS_PATH.relative_to(ROOT)),
        "comparison": str(COMPARISON_PATH.relative_to(ROOT)),
        "dataset_audit": str(AUDIT_PATH.relative_to(ROOT)),
        "test_metrics": {"binary": metrics["binary"]["test"], "risk": metrics["risk"]["test"]},
    }, indent=2))
    return metrics_document


if __name__ == "__main__":
    train_models()
