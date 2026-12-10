import json
from pathlib import Path

import pytest
from sklearn.metrics import accuracy_score, average_precision_score, roc_auc_score

from backend.app.main import _load_model_artifact
from backend.train_model import SPLIT_FILES, _load_split


def test_saved_binary_model_matches_held_out_test_metrics():
    artifact = _load_model_artifact()
    x_test, y_test, _, _ = _load_split("test", SPLIT_FILES["test"])
    model = artifact["model"]
    positive_index = list(model.classes_).index(1)
    probabilities = model.predict_proba(x_test)[:, positive_index]
    predictions = (probabilities >= artifact["decision_threshold"]).astype(int)

    metrics_path = Path(__file__).resolve().parents[1] / "backend" / "models" / "flood_random_forest_metrics.json"
    reported = json.loads(metrics_path.read_text(encoding="utf-8"))["test"]
    assert len(y_test) == reported["rows"]
    assert accuracy_score(y_test, predictions) == pytest.approx(reported["accuracy"], abs=1e-12)
    assert average_precision_score(y_test, probabilities) == pytest.approx(reported["average_precision"], abs=1e-12)
    assert roc_auc_score(y_test, probabilities) == pytest.approx(reported["roc_auc"], abs=1e-12)
    assert "provisional labels" in json.loads(metrics_path.read_text(encoding="utf-8"))["warning"]
