import json
from pathlib import Path

import pytest
from sklearn.metrics import accuracy_score, average_precision_score, roc_auc_score

from backend.app.main import _load_model_artifacts
from backend.train_model import SPLIT_FILES, _load_split


def test_saved_binary_model_matches_held_out_test_metrics():
    artifact, risk_artifact = _load_model_artifacts()
    _, x_test, labels = _load_split("test", SPLIT_FILES["test"])
    y_test = labels["binary"]
    model = artifact["model"]
    positive_index = list(model.classes_).index(1)
    probabilities = model.predict_proba(x_test)[:, positive_index]
    predictions = (probabilities >= artifact["decision_threshold"]).astype(int)

    metrics_path = Path(__file__).resolve().parents[1] / "backend" / "models" / "evaluation_metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    reported = metrics["test"]["binary"]
    assert len(y_test) == reported["rows"]
    assert accuracy_score(y_test, predictions) == pytest.approx(reported["accuracy"], abs=1e-12)
    assert average_precision_score(y_test, probabilities) == pytest.approx(reported["average_precision_pr_auc"], abs=1e-12)
    assert roc_auc_score(y_test, probabilities) == pytest.approx(reported["roc_auc"], abs=1e-12)
    assert "provisional labels" in metrics["warning"]

    _, x_risk, risk_labels = _load_split("test", SPLIT_FILES["test"])
    y_risk = risk_labels["risk"]
    risk_metrics = metrics["test"]["risk"]
    assert len(y_risk) == risk_metrics["rows"]
    assert len(risk_artifact["model"].predict(x_risk)) == len(y_risk)
    high_risk_recall = risk_metrics.get("high_risk_recall")
    assert high_risk_recall is not None and high_risk_recall >= 0
