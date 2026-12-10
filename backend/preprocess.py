
"""Clean a flood/weather CSV and write a reproducible preprocessing report.

Run from the project root with::

    python -m backend.preprocess [path/to/input.csv]

This module validates supplied labels but deliberately does not create labels
from weather thresholds. Provisional labels remain provisional after cleaning.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "flood_data.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
TARGET_CANDIDATES = ("flood_risk", "flood_event", "flood", "Flood", "target", "label", "Flood_Outcome")
LABEL_COLUMNS = (*TARGET_CANDIDATES, "Flood_Risk_Level")
MODEL_FEATURE_ALIASES = {
    "Rainfall": ("Rainfall", "rain_mm"),
    "Temperature": ("Temperature", "temperature_mean_c"),
    "Humidity": ("Humidity", "relative_humidity_mean_pct"),
    # River discharge is deliberately not an alias for river level.
    "River_Level": ("River_Level", "river_level_m"),
    "Soil_Moisture": ("Soil_Moisture", "soil_moisture_0_100cm_m3m3"),
}
MODEL_TARGET_ALIASES = ("Flood", "flood_risk", "Flood_Outcome")
RIVER_MEASUREMENT_COLUMNS = {
    "river_discharge_m3s",
    "river_discharge",
    "River_Level",
    "river_level",
    "river_level_m",
}
MODEL_NUMERIC_COLUMNS = {
    column
    for aliases in MODEL_FEATURE_ALIASES.values()
    for column in aliases
} | set(MODEL_TARGET_ALIASES)

# Broad physical bounds used to flag impossible values, not to classify floods.
NUMERIC_BOUNDS: dict[str, tuple[float, float]] = {
    "latitude": (26.0, 31.0),
    "longitude": (80.0, 89.0),
    "elevation_m": (0.0, 9000.0),
    "precipitation_mm": (0.0, 2000.0),
    "soil_moisture_0_100cm_m3m3": (0.0, 1.0),
    "rain_mm": (0.0, 2000.0),
    "temperature_mean_c": (-60.0, 60.0),
    "dew_point_mean_c": (-80.0, 60.0),
    "precipitation_hours": (0.0, 24.0),
    "relative_humidity_mean_pct": (0.0, 100.0),
    "wind_speed_max_kmh": (0.0, 400.0),
    "wind_gusts_max_kmh": (0.0, 500.0),
    "wind_direction_dominant_deg": (0.0, 360.0),
    "river_discharge_m3s": (0.0, 1_000_000.0),
}


def _json_value(value: Any) -> Any:
    """Convert numpy and pandas values to JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if pd.isna(value):
        return None
    return value


def build_model_xy(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, dict[str, str]]:
    """Build X/y only when all requested measurements align by date and location.

    River discharge is not accepted as a substitute for river level, and this
    function never fills missing measurements.
    """
    if not {"date", "location"}.issubset(frame.columns):
        raise ValueError("X/y extraction requires both date and location columns.")
    if frame[["date", "location"]].isna().any().any():
        raise ValueError("X/y extraction requires a date and location for every row.")
    if frame.duplicated(["date", "location"]).any():
        raise ValueError("X/y extraction requires one record per date/location pair.")

    source_columns: dict[str, str] = {}
    missing_features = []
    for requested, choices in MODEL_FEATURE_ALIASES.items():
        source = next((column for column in choices if column in frame.columns), None)
        if source is None:
            missing_features.append(requested)
        else:
            source_columns[requested] = source
    target = next((column for column in MODEL_TARGET_ALIASES if column in frame.columns), None)
    if missing_features or target is None:
        missing = missing_features + (["Flood"] if target is None else [])
        reason = "Missing required columns: " + ", ".join(missing)
        if "River_Level" in missing_features and "river_discharge_m3s" in frame.columns:
            reason += ". river_discharge_m3s is present, but discharge cannot replace river level"
        raise ValueError(reason + ".")

    X = frame[[source_columns[name] for name in MODEL_FEATURE_ALIASES]].copy()
    X.columns = list(MODEL_FEATURE_ALIASES)
    for column in X.columns:
        X[column] = pd.to_numeric(X[column], errors="coerce")
    y = pd.to_numeric(frame[target], errors="coerce").rename("Flood")
    if X.isna().any().any() or y.isna().any():
        raise ValueError("X/y extraction found missing or non-numeric values; no values were imputed.")
    if not y.isin([0, 1]).all():
        raise ValueError("Flood target must contain only binary values 0 and 1.")
    source_columns["Flood"] = target
    return X, y, source_columns


def preprocess_dataset(input_path: Path | str, output_dir: Path | str = OUTPUT_DIR) -> dict[str, Any]:
    """Clean a CSV, save it, and return a summary of the transformations."""
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    frame = pd.read_csv(input_path)
    if frame.empty:
        raise ValueError(f"Input dataset is empty: {input_path}")

    initial_rows = len(frame)
    duplicate_rows = int(frame.duplicated().sum())
    frame = frame.drop_duplicates().copy()

    missing_before = frame.isna().sum().to_dict()
    invalid_counts: dict[str, int] = {}

    if "date" in frame.columns:
        parsed_dates = pd.to_datetime(frame["date"], errors="coerce", utc=True)
        invalid_counts["date"] = int(parsed_dates.isna().sum() - frame["date"].isna().sum())
        frame["date"] = parsed_dates.dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Convert columns that are already numeric or are known measurements.
    for column in frame.columns:
        if column in NUMERIC_BOUNDS or column in MODEL_NUMERIC_COLUMNS or pd.api.types.is_numeric_dtype(frame[column]):
            converted = pd.to_numeric(frame[column], errors="coerce")
            invalid_counts[column] = int(converted.isna().sum() - frame[column].isna().sum())
            frame[column] = converted

    for column, (minimum, maximum) in NUMERIC_BOUNDS.items():
        if column not in frame.columns:
            continue
        values = frame[column]
        outside = values.notna() & ~values.between(minimum, maximum)
        invalid_counts[column] = invalid_counts.get(column, 0) + int(outside.sum())
        frame.loc[outside, column] = np.nan

    # Direction 360° is equivalent to 0° and is normalized to that value.
    if "wind_direction_dominant_deg" in frame.columns:
        frame.loc[frame["wind_direction_dominant_deg"] == 360, "wind_direction_dominant_deg"] = 0

    # Dew point above air temperature is physically inconsistent for matching
    # mean observations; mark it missing so the standard imputation handles it.
    if {"dew_point_mean_c", "temperature_mean_c"}.issubset(frame.columns):
        inconsistent = (
            frame["dew_point_mean_c"].notna()
            & frame["temperature_mean_c"].notna()
            & (frame["dew_point_mean_c"] > frame["temperature_mean_c"])
        )
        invalid_counts["dew_point_above_temperature"] = int(inconsistent.sum())
        frame.loc[inconsistent, "dew_point_mean_c"] = np.nan

    # Drop records with unusable dates or missing location identifiers; these
    # fields should not be guessed. Impute numeric measurements by location,
    # then by the overall median for locations with no remaining observations.
    dropped_missing_keys = 0
    required_keys = [column for column in ("date", "location") if column in frame.columns]
    if required_keys:
        keep = frame[required_keys].notna().all(axis=1)
        dropped_missing_keys = int((~keep).sum())
        frame = frame.loc[keep].copy()
    if {"date", "location"}.issubset(frame.columns):
        duplicate_keys = frame.duplicated(["date", "location"])
        if duplicate_keys.any():
            raise ValueError(
                "Input has multiple records for the same date/location pair; "
                "resolve them before aligning model features."
            )

    target = next((name for name in TARGET_CANDIDATES if name in frame.columns), None)
    invalid_label_counts: dict[str, int] = {}
    for column in LABEL_COLUMNS:
        if column not in frame.columns:
            continue
        values = pd.to_numeric(frame[column], errors="coerce")
        allowed = [0, 1, 2] if column == "Flood_Risk_Level" else [0, 1]
        invalid = values.isna() | ~values.isin(allowed)
        invalid_label_counts[column] = int(invalid.sum())
        frame[column] = values.mask(invalid)

    label_consistency_issues = 0
    if {"Flood_Outcome", "Flood_Risk_Level"}.issubset(frame.columns):
        both_present = frame["Flood_Outcome"].notna() & frame["Flood_Risk_Level"].notna()
        label_consistency_issues = int(
            (both_present & (frame["Flood_Outcome"] != (frame["Flood_Risk_Level"] == 2).astype(int))).sum()
        )

    excluded_from_imputation = {"dhm_station", target}
    numeric_columns = [
        column
        for column in frame.select_dtypes(include=["number"]).columns
        if column not in excluded_from_imputation and column not in RIVER_MEASUREMENT_COLUMNS
    ]
    if "location" in frame.columns:
        for column in numeric_columns:
            by_location = frame.groupby("location", dropna=False)[column].transform("median")
            frame[column] = frame[column].fillna(by_location)
    for column in numeric_columns:
        if frame[column].isna().any():
            median = frame[column].median()
            if pd.notna(median):
                frame[column] = frame[column].fillna(median)

    # A label column, when present, must be populated and numeric; remove rows
    # without a usable label rather than filling a target with a guessed class.
    class_balance: dict[str, Any] | None = None
    if target:
        label_values = pd.to_numeric(frame[target], errors="coerce")
        bad_labels = label_values.isna() | ~label_values.isin([0, 1])
        dropped_bad_labels = int(bad_labels.sum())
        frame = frame.loc[~bad_labels].copy()
        frame[target] = label_values.loc[~bad_labels].astype("int64")
        class_counts = frame[target].value_counts().sort_index().to_dict()
        class_balance = {"0": int(class_counts.get(0, 0)), "1": int(class_counts.get(1, 0))}
    else:
        dropped_bad_labels = 0

    # Remove rows still missing numeric measurements (for example, a whole
    # measurement column containing no usable values and therefore no median).
    remaining_numeric = frame.select_dtypes(include=["number"]).columns
    rows_before_numeric_drop = len(frame)
    frame = frame.dropna(subset=list(remaining_numeric)).copy()
    dropped_unfillable = rows_before_numeric_drop - len(frame)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{input_path.stem}_cleaned.csv"
    frame.to_csv(output_path, index=False)

    # Save X/y separately only when a real binary label exists.
    feature_path = label_path = None
    model_feature_path = model_label_path = None
    model_matrix_available = False
    model_matrix_error = None
    model_feature_sources = None
    if target:
        feature_columns = [column for column in frame.columns if column not in LABEL_COLUMNS]
        label_columns = [column for column in LABEL_COLUMNS if column in frame.columns]
        feature_path = output_dir / f"{input_path.stem}_features.csv"
        label_path = output_dir / f"{input_path.stem}_labels.csv"
        frame[feature_columns].to_csv(feature_path, index=False)
        frame[label_columns].to_csv(label_path, index=False)

    try:
        X, y, model_feature_sources = build_model_xy(frame)
        model_feature_path = output_dir / f"{input_path.stem}_model_features.csv"
        model_label_path = output_dir / f"{input_path.stem}_model_labels.csv"
        X.to_csv(model_feature_path, index=False)
        y.to_frame().to_csv(model_label_path, index=False)
        model_matrix_available = True
    except ValueError as error:
        model_matrix_error = str(error)

    summary: dict[str, Any] = {
        "input_file": str(input_path),
        "output_file": str(output_path),
        "rows_input": initial_rows,
        "rows_output": len(frame),
        "duplicate_rows_removed": duplicate_rows,
        "missing_values_before_cleaning": missing_before,
        "invalid_or_unrealistic_values_flagged": invalid_counts,
        "rows_dropped_missing_date_or_location": dropped_missing_keys,
        "rows_dropped_invalid_target": dropped_bad_labels,
        "rows_dropped_unfillable_numeric_values": dropped_unfillable,
        "missing_values_after_cleaning": frame.isna().sum().to_dict(),
        "target_column": target,
        "label_invalid_value_counts": invalid_label_counts,
        "label_consistency_issues": label_consistency_issues,
        "class_counts_0_and_1": class_balance,
        "feature_file": str(feature_path) if feature_path else None,
        "label_file": str(label_path) if label_path else None,
        "model_matrix_available": model_matrix_available,
        "model_feature_sources": model_feature_sources,
        "model_matrix_error": model_matrix_error,
        "model_feature_file": str(model_feature_path) if model_feature_path else None,
        "model_target_file": str(model_label_path) if model_label_path else None,
        "note": (
            "No flood target column was found; flood/non-flood class counts and separate labels are unavailable."
            if target is None
            else (
                "Flood_Outcome is a provisional binary target; it was separated from input features. "
                "Verify its source, event definition, location, and forecast horizon before interpreting model results."
                if target == "Flood_Outcome"
                else "Binary target values 0 and 1 were separated from the input features."
            )
        ),
    }
    report_path = output_dir / f"{input_path.stem}_preprocessing_report.json"
    report_path.write_text(json.dumps(_json_value(summary), indent=2), encoding="utf-8")
    summary["report_file"] = str(report_path)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean a Nepal flood weather CSV.")
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT, help="Path to the source CSV")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR, help="Directory for cleaned data and report")
    args = parser.parse_args()

    summary = preprocess_dataset(args.input, args.output_dir)
    print(json.dumps(_json_value(summary), indent=2))


if __name__ == "__main__":
    main()
