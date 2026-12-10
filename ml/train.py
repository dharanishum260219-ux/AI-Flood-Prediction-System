"""Train the structured-data demo classifiers on the generated sample rows."""
from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from ml.data_preprocessing import FEATURES, load_dataset, prepare_xy

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "ml" / "models"


def train():
    frame = load_dataset()
    x, y = prepare_xy(frame)
    if y.nunique() != 2:
        raise ValueError("The demo dataset must contain both flood_event classes.")
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    models = {
        "random_forest": RandomForestClassifier(
            n_estimators=200, random_state=42, class_weight="balanced", n_jobs=-1
        ),
    }
    try:
        from xgboost import XGBClassifier
    except ImportError as exc:
        raise RuntimeError("Install backend requirements to train XGBoost.") from exc
    models["xgboost"] = XGBClassifier(
        n_estimators=200, max_depth=4, learning_rate=0.05,
        subsample=0.9, colsample_bytree=0.9, eval_metric="logloss",
        random_state=42, n_jobs=-1,
    )

    for name, model in models.items():
        model.fit(x, y)
        predictions = model.predict(x)
        joblib.dump({"model": model, "features": FEATURES, "target": "flood_event", "name": name}, MODEL_DIR / f"{name}.joblib")
        print(f"{name}: training accuracy {accuracy_score(y, predictions):.3f}")
        print(confusion_matrix(y, predictions))
        print(classification_report(y, predictions, zero_division=0))
    print("Demo metrics are in-sample software checks, not evidence of real-world forecast quality.")


if __name__ == "__main__":
    train()
