"""FastAPI application for the FloodWatch demo and trained dataset model."""

from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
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
from ..train_model import FEATURES, TARGET
from ..schemas.api import Error

MODEL_PATH = ROOT / "backend" / "models" / "flood_random_forest.joblib"
RISK_MODEL_PATH = ROOT / "backend" / "models" / "flood_risk_level_random_forest.joblib"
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


def _load_model_artifact() -> dict[str, Any]:
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Trained Random Forest artifact not found: {MODEL_PATH}")
    artifact = joblib.load(MODEL_PATH)
    if not isinstance(artifact, dict) or "model" not in artifact or "features" not in artifact:
        raise ValueError("Trained model artifact has an invalid format.")
    if artifact["features"] != FEATURES or artifact.get("target") != TARGET:
        raise ValueError("Trained model feature or target metadata does not match this API.")
    model = artifact["model"]
    if not callable(getattr(model, "predict_proba", None)):
        raise ValueError("Trained model does not provide probability predictions.")
    if 1 not in list(getattr(model, "classes_", [])):
        raise ValueError("Trained model does not include positive class 1.")
    return artifact


def _load_risk_model_artifact() -> dict[str, Any]:
    if not RISK_MODEL_PATH.is_file():
        raise FileNotFoundError(f"Three-class risk model artifact not found: {RISK_MODEL_PATH}")
    artifact = joblib.load(RISK_MODEL_PATH)
    if not isinstance(artifact, dict) or artifact.get("features") != FEATURES or artifact.get("target") != "Flood_Risk_Level":
        raise ValueError("Three-class risk model feature or target metadata does not match this API.")
    model = artifact.get("model")
    if not callable(getattr(model, "predict_proba", None)) or list(getattr(model, "classes_", [])) != [0, 1, 2]:
        raise ValueError("Three-class risk model must provide probabilities for labels 0, 1, and 2.")
    return artifact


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
        app.state.flood_model = _load_model_artifact()
        LOGGER.info("Loaded trained flood model from %s", MODEL_PATH)
    except (FileNotFoundError, ValueError) as exc:
        app.state.model_load_error = str(exc)
        LOGGER.warning("Trained flood model unavailable: %s", exc)
    except Exception as exc:  # A corrupt/incompatible artifact must not break health checks.
        app.state.model_load_error = f"Could not load trained model ({type(exc).__name__})."
        LOGGER.exception("Could not load trained flood model")
    try:
        app.state.risk_model = _load_risk_model_artifact()
    except (FileNotFoundError, ValueError) as exc:
        app.state.risk_model_load_error = str(exc)
        LOGGER.warning("Three-class risk model unavailable: %s", exc)
    except Exception as exc:
        app.state.risk_model_load_error = f"Could not load risk model ({type(exc).__name__})."
        LOGGER.exception("Could not load three-class risk model")
    yield


app = FastAPI(
    title="Flood Monitoring and Prediction API",
    version="1.1.0",
    description="Demonstration API with a provisional-label Random Forest model.",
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
        "trained_model": "RandomForestClassifier (three provisional risk classes)",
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
            detail=request.app.state.model_load_error or "Trained model is unavailable.",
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
        "model": "random_forest_three_class",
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
