from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from ml.data_preprocessing import FEATURES

MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_FILES = {"xgboost": "xgboost.joblib", "random_forest": "random_forest.joblib"}

def load_model(model_name="xgboost"):
    if model_name not in MODEL_FILES:
        raise ValueError(f"Unsupported prediction model: {model_name}")
    model_path = MODEL_DIR / MODEL_FILES[model_name]
    if not model_path.exists():
        raise FileNotFoundError("Model artifact is missing. From the project root, run: python -m ml.train")
    return joblib.load(model_path)

def predict_probability(values, model_name="xgboost"):
    artifact = load_model(model_name)
    row = pd.DataFrame([[values[name] for name in artifact["features"]]], columns=artifact["features"])
    return float(artifact["model"].predict_proba(row)[0][1])

if __name__ == "__main__":
    demo = dict(zip(FEATURES, [86.4, 142.7, 4.28, .42, 120, 3.5, 2.4]))
    print(f"Illustrative positive-class probability: {predict_probability(demo):.1%}")
