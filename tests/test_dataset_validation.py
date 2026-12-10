import pandas as pd
import pytest

from backend.train_model import FEATURES, _load_split


def _dataset():
    return pd.DataFrame({
        "date": ["2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"],
        "location": ["Test station", "Test station"],
        **{feature: [1.0, 2.0] for feature in FEATURES},
        "Flood_Outcome": [0, 1],
    })


def test_training_data_rejects_missing_feature_instead_of_imputing(tmp_path):
    frame = _dataset()
    frame.loc[0, "river_discharge_m3s"] = None
    path = tmp_path / "missing_feature.csv"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="missing or non-numeric"):
        _load_split("test", path)


def test_training_data_rejects_non_numeric_feature(tmp_path):
    frame = _dataset()
    frame["rain_mm"] = ["unknown", "2.0"]
    path = tmp_path / "invalid_feature.csv"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="missing or non-numeric"):
        _load_split("test", path)


def test_training_data_rejects_out_of_domain_labels(tmp_path):
    frame = _dataset()
    frame["Flood_Outcome"] = [0, 2]
    path = tmp_path / "invalid_label.csv"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="only 0 and 1"):
        _load_split("test", path)
