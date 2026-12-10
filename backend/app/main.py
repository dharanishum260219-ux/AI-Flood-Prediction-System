"""FastAPI application for the FloodWatch demo and trained dataset model."""

from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from xgboost import XGBClassifier
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

from ..api.routes import router as demo_router
from ..api.weather import router as weather_router
from ..api.rainfall import router as rainfall_router
from ..api.river import router as river_router
from ..api.prediction import router as prediction_router
from ..api.predictions import router as predictions_router
from ..api.history import router as chart_history_router
from ..api.alerts import router as alerts_router
from ..api.locations import router as locations_router
from ..database.connection import initialize_database
from ..services.history_service import save_prediction
FEATURES = [
    "rain_mm", "temperature_mean_c", "relative_humidity_mean_pct",
    "river_discharge_m3s", "soil_moisture_0_100cm_m3m3",
]
TARGET = "Flood_Outcome"
from ..schemas.api import Error

MODEL_DIR = ROOT / "backend" / "models"
MODEL_PATH = MODEL_DIR / "xgboost_flood_binary.json"
RISK_MODEL_PATH = MODEL_DIR / "xgboost_flood_risk.json"
MODEL_METADATA_PATH = MODEL_DIR / "model_metadata.json"
LOGGER = logging.getLogger(__name__)
RISK_DISCLAIMER = (
    "Demonstration only. The model uses provisional labels and same-day measurements; "
    "it is not a validated forecast, official warning, or emergency guidance."
)


class DatasetPredictionRequest(BaseModel):
    """One row using the exact measurements accepted by the trained model."""

    model_config = ConfigDict(extra="forbid")

    date: date
    location: str = Field(min_length=1, max_length=120)
    rain_mm: float = Field(ge=0, le=2000)
    temperature_mean_c: float = Field(ge=-60, le=60)
    relative_humidity_mean_pct: float = Field(ge=0, le=100)
    river_discharge_m3s: float = Field(ge=0, le=1_000_000)
    soil_moisture_0_100cm_m3m3: float = Field(ge=0, le=1)


class DatasetPredictionResponse(BaseModel):
    date: date
    location: str
    category: Literal["Low Risk", "Moderate Risk", "High Risk"]
    category_range: str
    probability: float = Field(ge=0, le=1)
    probability_percent: float = Field(ge=0, le=100)
    data_kind: str
    model: str
    disclaimer: str


def _load_model_artifacts() -> tuple[dict[str, Any], dict[str, Any]]:
    if not MODEL_METADATA_PATH.is_file():
        raise FileNotFoundError(f"XGBoost model metadata is missing: {MODEL_METADATA_PATH}")
    import json
    metadata = json.loads(MODEL_METADATA_PATH.read_text(encoding="utf-8"))
    features = metadata.get("feature_order")
    if features != FEATURES or metadata.get("model_name") != "XGBoost":
        raise ValueError("XGBoost feature order or model metadata does not match this API.")
    artifacts = []
    for key, path, target, classes in (
        ("binary", MODEL_PATH, TARGET, [0, 1]),
        ("risk", RISK_MODEL_PATH, "Flood_Risk_Level", [0, 1, 2]),
    ):
        if not path.is_file():
            raise FileNotFoundError(f"XGBoost artifact for {target} is missing: {path}")
        model = XGBClassifier()
        model.load_model(path)
        model_features = list(model.get_booster().feature_names or [])
        if model_features and model_features != features:
            raise ValueError(f"XGBoost feature order for {target} does not match metadata.")
        if not callable(getattr(model, "predict_proba", None)) or list(model.classes_) != classes:
            raise ValueError(f"XGBoost {target} model has invalid probability classes.")
        details = metadata["models"][key]
        artifacts.append({"model": model, "features": features, "target": target,
                          "classes": classes, "decision_threshold": details.get("decision_threshold", 0.5),
                          "model_version": metadata.get("model_version"), "metadata": metadata})
    return artifacts[0], artifacts[1]


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        initialize_database()
    except Exception:
        LOGGER.exception("Could not initialize FloodWatch SQLite database")
    app.state.flood_model = None
    app.state.model_load_error = None
    app.state.risk_model = None
    app.state.risk_model_load_error = None
    try:
        app.state.flood_model, app.state.risk_model = _load_model_artifacts()
        LOGGER.info("Loaded XGBoost flood and risk models from %s", MODEL_DIR)
    except (FileNotFoundError, ValueError) as exc:
        app.state.model_load_error = str(exc)
        app.state.risk_model_load_error = str(exc)
        LOGGER.warning("XGBoost models unavailable: %s", exc)
    except Exception as exc:  # A corrupt/incompatible artifact must not break health checks.
        app.state.model_load_error = f"Could not load trained model ({type(exc).__name__})."
        app.state.risk_model_load_error = app.state.model_load_error
        LOGGER.exception("Could not load XGBoost models")
    yield


app = FastAPI(
    title="Flood Monitoring and Prediction API",
    version="1.1.0",
    description="Research API using two XGBoost models trained on provisional flood labels.",
    servers=[{"url": "http://127.0.0.1:8000", "description": "Local development server"}],
    lifespan=lifespan,
)
app.openapi_version = "3.0.0"
_fastapi_openapi = app.openapi

def _contract_openapi():
    schema = _fastapi_openapi()
    def convert_oas_30(value):
        if isinstance(value, list):
            return [convert_oas_30(item) for item in value]
        if not isinstance(value, dict):
            return value
        if "anyOf" in value:
            choices = value["anyOf"]
            non_null = [item for item in choices if item.get("type") != "null"]
            if len(non_null) == 1 and len(non_null) != len(choices):
                converted = convert_oas_30(non_null[0])
                converted["nullable"] = True
                if "title" in value:
                    converted["title"] = value["title"]
                return converted
        converted = {key: convert_oas_30(child) for key, child in value.items() if key != "const"}
        if "const" in value and "enum" not in value:
            converted["enum"] = [value["const"]]
        return converted

    schema = convert_oas_30(schema)
    # FastAPI 0.166 marks the default 422 `detail` property optional even though
    # its validation handler always returns it; the checked-in contract requires it.
    schema["components"]["schemas"].setdefault("HTTPValidationError", {})["required"] = ["detail"]
    app.openapi_schema = schema
    return schema

app.openapi = _contract_openapi

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key"],
)
app.include_router(demo_router, prefix="/api")
app.include_router(weather_router, prefix="/api")
app.include_router(rainfall_router, prefix="/api")
app.include_router(river_router, prefix="/api")
app.include_router(prediction_router, prefix="/api")
app.include_router(predictions_router, prefix="/api")
app.include_router(chart_history_router, prefix="/api")
app.include_router(alerts_router, prefix="/api")
app.include_router(locations_router, prefix="/api")


@app.get("/api/model-status")
def model_status(request: Request):
    artifact = request.app.state.risk_model
    return {
        "trained_model_ready": artifact is not None,
        "trained_model": "XGBClassifier (three provisional risk classes)",
        "features": artifact["features"] if artifact is not None else FEATURES,
        "target": "Flood_Risk_Level",
        "data_kind": "provisional-label dataset",
        "load_error": request.app.state.risk_model_load_error,
    }


@app.post("/api/model/predict", response_model=DatasetPredictionResponse)
def predict_with_trained_model(payload: DatasetPredictionRequest, request: Request):
    artifact = request.app.state.risk_model
    if artifact is None:
        raise HTTPException(
            status_code=503,
            detail=request.app.state.risk_model_load_error or "Trained XGBoost model is unavailable.",
        )

    input_values = payload.model_dump()
    features = artifact["features"]
    row = pd.DataFrame([[input_values[name] for name in features]], columns=features)
    if not np.isfinite(row.to_numpy(dtype=float)).all():
        raise HTTPException(status_code=422, detail="All model measurements must be finite numbers.")

    model = artifact["model"]
    class_probabilities = model.predict_proba(row)[0]
    class_index = int(np.argmax(class_probabilities))
    risk_level = int(model.classes_[class_index])
    category = {0: "Low Risk", 1: "Moderate Risk", 2: "High Risk"}[risk_level]
    probability = float(class_probabilities[class_index])
    category_range = f"Supplied Flood_Risk_Level class {risk_level}; provisional label"
    result = {
        "date": payload.date,
        "location": payload.location,
        "category": category,
        "category_range": category_range,
        "probability": round(probability, 4),
        "probability_percent": round(probability * 100, 1),
        "data_kind": "provisional-label dataset model",
        "model": "xgboost_three_class",
        "disclaimer": RISK_DISCLAIMER,
    }
    save_prediction(payload.model_dump(mode="json"), result)
    return result


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, sqlite3.Error):
        return JSONResponse(status_code=503, content=Error(code="DATABASE_UNAVAILABLE", message="SQLite service is unavailable.").model_dump())
    LOGGER.exception("Unhandled API error for %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    message = exc.detail if isinstance(exc.detail, str) else "Request could not be completed."
    return JSONResponse(
        status_code=exc.status_code, headers=exc.headers,
        content=Error(code=f"HTTP_{exc.status_code}", message=message).model_dump(),
    )


@app.get("/")
def root():
    return {"name": "FloodWatch API", "docs": "/docs", "model_endpoint": "/api/model/predict"}
