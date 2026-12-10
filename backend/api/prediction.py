"""Binary flood and three-class risk predictions from validated XGBoost models."""
from datetime import datetime, timezone
from uuid import uuid4
import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Request
from ..schemas.api import DataProvenance, Error, Prediction, PredictionRequest
from ..services.history_service import save_api_prediction
from ..services.alert_service import create_prediction_dashboard_alert

router = APIRouter()

@router.post("/predict", response_model=Prediction, response_model_exclude_none=True, responses={400: {"model": Error}, 503: {"model": Error}})
def predict(payload: PredictionRequest, request: Request):
    binary = request.app.state.flood_model
    risk = request.app.state.risk_model
    if binary is None or risk is None:
        detail = request.app.state.model_load_error or request.app.state.risk_model_load_error or "A required XGBoost model is unavailable."
        raise HTTPException(status_code=503, detail=detail)
    values = payload.model_dump()
    inputs = {"rain_mm": values["rain_mm"], "temperature_mean_c": values["temperature_mean_c"],
              "relative_humidity_mean_pct": values["relative_humidity_mean_pct"],
              "river_discharge_m3s": values["river_discharge_m3s"],
              "soil_moisture_0_100cm_m3m3": values["soil_moisture"]}
    expected = binary["features"]
    if expected != risk["features"] or list(expected) != list(inputs):
        raise HTTPException(status_code=503, detail=f"Model feature mismatch. Required ordered features: {expected}.")
    row = pd.DataFrame([[inputs[name] for name in expected]], columns=expected)
    if not np.isfinite(row.to_numpy(dtype=float)).all():
        raise HTTPException(status_code=422, detail="All model measurements must be finite numbers.")
    binary_model = binary["model"]
    binary_classes = list(binary_model.classes_)
    if 1 not in binary_classes:
        raise HTTPException(status_code=503, detail="Binary model has no positive Flood class.")
    flood_probability = float(binary_model.predict_proba(row)[0][binary_classes.index(1)])
    decision_threshold = float(binary.get("decision_threshold", 0.5))
    flood_outcome = int(flood_probability >= decision_threshold)

    risk_model = risk["model"]
    risk_classes = list(risk_model.classes_)
    if risk_classes != [0, 1, 2]:
        raise HTTPException(status_code=503, detail="Risk model must contain supplied classes 0, 1, and 2.")
    risk_probabilities = risk_model.predict_proba(row)[0]
    flood_risk_level = int(risk_classes[int(np.argmax(risk_probabilities))])
    created = datetime.now(timezone.utc)
    consistency_warning = None
    if flood_outcome != int(flood_risk_level == 2):
        consistency_warning = ("The binary flood outcome and three-class risk result disagree. "
                              "Both model outputs are shown independently; review the provisional labels.")
    model_version = binary.get("model_version")
    provenance = DataProvenance(
        dataSource="XGBoost models trained on provisional Flood_Outcome and Flood_Risk_Level CSV labels",
        dataType="simulated", isSimulated=True, retrievedAt=created,
    )
    result = {
        "predictionId": str(uuid4()), "location": payload.location, "latitude": payload.latitude,
        "longitude": payload.longitude, "floodProbability": flood_probability,
        "floodRiskLevel": flood_risk_level, "floodOutcome": flood_outcome,
        "model": "XGBoost (binary and three-class)", "modelVersion": model_version,
        "riskProbabilities": {str(label): float(risk_probabilities[i]) for i, label in enumerate(risk_classes)},
        "inputFeatures": inputs, "consistencyWarning": consistency_warning,
        "warning": "Model-based research estimate only; not an official warning or emergency guidance.",
        "createdAt": created, "provenance": provenance,
    }
    prediction_inputs = payload.model_dump(mode="json")
    save_api_prediction(prediction_inputs, result)
    create_prediction_dashboard_alert(prediction_inputs, result)
    return result
