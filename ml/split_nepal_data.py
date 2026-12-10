"""Create chronological train/validation/test CSV splits by unique date."""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = ROOT / "data" / "processed" / "flood_data_cleaned.csv"
OUTPUT_DIR = ROOT / "data" / "splits"


def split_dataset() -> dict:
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Cleaned dataset not found: {INPUT_PATH}")

    frame = pd.read_csv(INPUT_PATH)
    if "date" not in frame.columns:
        raise ValueError("Dataset must include a date column for chronological splitting.")
    dates = pd.to_datetime(frame["date"], errors="coerce", utc=True)
    if dates.isna().any():
        raise ValueError("Dataset contains missing or invalid dates; clean them before splitting.")

    frame = frame.assign(_split_date=dates).sort_values(["_split_date", "location"])
    unique_dates = pd.Index(frame["_split_date"].drop_duplicates().sort_values())
    if len(unique_dates) < 3:
        raise ValueError("At least three distinct dates are needed for chronological splitting.")

    train_end = int(len(unique_dates) * 0.70)
    validation_end = int(len(unique_dates) * 0.85)
    if train_end < 1 or validation_end <= train_end or validation_end >= len(unique_dates):
        raise ValueError("Not enough distinct dates to create all three chronological splits.")

    boundaries = {
        "training": (unique_dates[0], unique_dates[train_end - 1]),
        "validation": (unique_dates[train_end], unique_dates[validation_end - 1]),
        "testing": (unique_dates[validation_end], unique_dates[-1]),
    }
    summary = {}
    for name, (start, end) in boundaries.items():
        part = frame.loc[frame["_split_date"].between(start, end)].drop(columns="_split_date")
        part = part.sort_values(["date", "location"])
        output_path = OUTPUT_DIR / f"flood_data_{name}.csv"
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        part.to_csv(output_path, index=False)
        summary[name] = {
            "file": str(output_path.relative_to(ROOT)),
            "rows": len(part),
            "distinct_dates": int(part["date"].nunique()),
            "row_share": len(part) / len(frame),
            "start_date": str(part["date"].min()),
            "end_date": str(part["date"].max()),
        }

    # Assert that the written partitions cover every row and do not share dates.
    if sum(item["rows"] for item in summary.values()) != len(frame):
        raise ValueError("Split row counts do not add up to the source dataset.")
    if not (
        summary["training"]["end_date"] < summary["validation"]["start_date"]
        and summary["validation"]["end_date"] < summary["testing"]["start_date"]
    ):
        raise ValueError("Chronological split boundaries overlap or are out of order.")

    manifest = {
        "source": str(INPUT_PATH.relative_to(ROOT)),
        "method": "Chronological split by unique date; no shuffling; all locations on a date stay together.",
        "requested_shares": {"training": 0.70, "validation": 0.15, "testing": 0.15},
        "source_rows": len(frame),
        "source_distinct_dates": len(unique_dates),
        "splits": summary,
        "note": "Flood_Outcome and Flood_Risk_Level are provisional labels. Keep both out of model input features.",
    }
    manifest_path = OUTPUT_DIR / "split_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(split_dataset(), indent=2))
