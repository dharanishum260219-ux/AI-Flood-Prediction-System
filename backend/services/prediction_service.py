import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ml.predict import predict_probability

DISCLAIMER = "Demonstration output only. Not a forecast, official warning, or emergency guidance."

def predict_risk(values, model_name="xgboost"):
    probability = predict_probability(values, model_name)
    if probability < 0.25:
        category, category_range = "Low Risk", "Below 25%"
    elif probability < 0.50:
        category, category_range = "Moderate Risk", "25% to below 50%"
    elif probability < 0.75:
        category, category_range = "High Risk", "50% to below 75%"
    else:
        category, category_range = "Severe Risk", "75% to 100%"
    return {
        "category": category,
        "category_range": category_range,
        "probability": round(probability, 4),
        "probability_percent": round(probability * 100, 1),
        "data_kind": "synthetic demonstration model",
        "model": model_name,
        "disclaimer": DISCLAIMER,
    }
