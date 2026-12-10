# AI-Based Flood Risk Prediction and Early Warning System

FloodWatch is a research prototype using React/Vite, FastAPI, SQLite, and two trained XGBoost classifiers. It displays location, weather, rainfall, river-data availability, model estimates, saved predictions, and dashboard notices.

> **Research prototype:** dataset labels are provisional and their source and event horizon are undocumented. Predictions are not validated flood forecasts, official warnings, or emergency guidance. Follow official local authorities. No live river gauge or email/SMS delivery is configured.

## Table of contents

- [Overview](#overview)
- [System architecture](#system-architecture)
- [Project structure](#project-structure)
- [Dataset and model](#dataset-and-model)
- [Setup (Windows PowerShell)](#setup-windows-powershell)
- [Train and run](#train-and-run)
- [API endpoints](#api-endpoints)
- [Environment variables](#environment-variables)
- [SQLite and migrations](#sqlite-and-migrations)
- [Tests and build](#tests-and-build)
- [Troubleshooting](#troubleshooting)

## Overview

FloodWatch is a full-stack research prototype for exploring rainfall and weather conditions and recording model-based flood risk estimates for configured stations. The React/Vite dashboard communicates with a FastAPI backend, which retrieves weather and precipitation from Open-Meteo, validates prediction inputs, runs two XGBoost classifiers, and stores successful results and dashboard notices in SQLite.

The two classifiers return related but separate outputs: a binary Flood / No Flood estimate and a Low / Medium / High Risk class. The dashboard also provides a station map, forecast and historical rainfall views, prediction history, and dashboard-only alerts. Required humidity, river-discharge, and soil-moisture inputs must be supplied when verified readings are unavailable; the application does not invent them.

**Important limitations:** the dataset labels are provisional and their definitions and forecast horizon are undocumented. The bundled station/discharge CSV is demonstration data, not a live gauge feed; river water level is therefore unavailable. Model estimates are not validated forecasts or official emergency warnings. The system has no configured SMS or email delivery.

## Project structure

```text
backend/
  api/                 FastAPI routes for observations, predictions, history, alerts, locations
  app/main.py          FastAPI app, CORS, startup model loading, OpenAPI
  database/            SQLite schema and connections; additive migrations
  models/              XGBoost JSON models, metadata, metrics, comparison and evaluation plots
  schemas/             Pydantic request and response models
  services/            Open-Meteo, history persistence, dashboard alert logic
  train_model.py       Dataset audit, temporal CV, training and evaluation for both targets
data/
  raw/flood_data.csv   Original station and weather dataset (preserved)
  processed/           Audits and preprocessing reports
  splits/              Chronological date-grouped train/validation/test CSVs
docs/architecture.md  System architecture and model data flow
frontend/              React/Vite dashboard, API client and styles
ml/                    Data utilities and legacy-compatible XGBoost entry points
tests/                 API, dataset, database, OpenAPI, model and integration tests
```

## System architecture

```mermaid
flowchart TB
  subgraph Client["Client layer · React + Vite"]
    User[Operator]
    UI[React dashboard pages and reusable components]
    APIClient[Central Axios API service]
    Map[Leaflet station map and map tile layers]
    User --> UI
    UI --> Map
    UI <--> APIClient
  end

  subgraph Transport["Development transport"]
    Proxy[Vite /api proxy · port 5173]
  end

  subgraph Service["Application layer · FastAPI · port 8000"]
    Routes[Health, location, weather, rainfall, river, prediction, history and alert routes]
    Providers[Data collection and validation services]
    Inference[Prediction service · ordered feature validation]
    AlertLogic[Dashboard alert and duplicate suppression]
  end

  subgraph Sources["Data sources"]
    OpenMeteo[Open-Meteo weather and precipitation APIs]
    CSV[Bundled station and demonstration observation CSV]
    Operator[Operator-supplied humidity, discharge and soil moisture]
    Tiles[OpenStreetMap · Esri · CARTO map tiles]
  end

  subgraph Models["Model layer · loaded at backend startup"]
    Binary[XGBoost binary classifier<br/>Flood_Outcome · 0 / 1]
    Risk[XGBoost three-class classifier<br/>Flood_Risk_Level · 0 / 1 / 2]
    Metadata[Feature order and model metadata]
  end

  DB[(SQLite · locations, predictions, history and alerts)]

  APIClient -->|/api requests in development| Proxy --> Routes
  APIClient -.->|Configured API base URL in deployment| Routes
  Routes --> Providers
  Providers <-->|Weather and rainfall requests| OpenMeteo
  Providers -->|Station metadata and historical demo data| CSV
  Map --> Tiles
  UI -->|Required measured inputs| Operator
  Operator --> Inference
  Routes --> Inference
  Inference -->|Five validated features, same order| Binary
  Inference -->|Five validated features, same order| Risk
  Metadata --> Inference
  Inference -->|Successful prediction record| DB
  Inference --> AlertLogic -->|Deduplicated dashboard notice| DB
  Routes <-->|Read and write application records| DB
  Routes -->|JSON responses and provenance| APIClient
```

### Request and prediction flow

1. The dashboard requests station, weather, rainfall, gauge-availability, history, and alert data through the centralized Axios client. During local development, Vite proxies `/api` to FastAPI; deployments can configure the API base URL directly.
2. FastAPI obtains weather and precipitation from Open-Meteo and station metadata from the bundled CSV. Gauge availability is reported explicitly; synthetic historical discharge is not presented as live river level.
3. For a prediction, the frontend submits location context and required measurements. Pydantic validates the request, and the backend arranges the five model features in the metadata-defined order before calling both XGBoost classifiers.
4. FastAPI returns the binary outcome, risk class, probabilities, model version, input provenance, and any disagreement notice. Successful predictions and generated dashboard alerts are saved to SQLite and can be retrieved by the history and alert routes.

The map uses Leaflet with selectable OpenStreetMap, Esri, or CARTO tiles. Map markers represent configured stations and saved model predictions; they do not represent observed flood boundaries. River and alert data are displayed only when returned by the backend. Alerts are dashboard-only and do not send SMS or email.

## Dataset and model

The source dataset has 13,390 rows from 2023-01-01 through 2026-08-31 across 10 locations. The inspected model inputs are numeric, complete, within expected bounds, and ordered exactly as follows:

1. `rain_mm` (mm)
2. `temperature_mean_c` (°C)
3. `relative_humidity_mean_pct` (%)
4. `river_discharge_m3s` (m³/s; discharge is not water level)
5. `soil_moisture_0_100cm_m3m3` (m³/m³)

The two targets are `Flood_Outcome` (0 = No Flood, 1 = Flood) and `Flood_Risk_Level` (0 = Low, 1 = Medium, 2 = High). They are not independently verified: in every source row, `Flood_Outcome=1` exactly when `Flood_Risk_Level=2`. The low/medium distinction and flood-label definition are undocumented. Therefore the metrics below measure agreement with these provisional labels, not real-world forecasting skill.

Training reuses the date-grouped chronological 70/15/15 splits (9,370/2,010/2,010 rows), runs three-fold time-series CV within training data, selects parameters on CV, uses validation early stopping, and reports the held-out test only after selection. The binary threshold is selected on validation using F2 to favor flood recall. There is no imputation/encoding/scaling because all five features are present and numeric; no target or location identifier is used as a model input. Training never changes labels or the raw CSV.

### Held-out test results

| Model | Accuracy | Precision | Recall | F1 | Additional |
| --- | ---: | ---: | ---: | ---: | --- |
| XGBoost binary | 0.9114 | 0.5596 | 0.9643 | 0.7082 | PR-AUC 0.8584; ROC-AUC 0.9807; flood support 224 |
| XGBoost risk, 3 classes | 0.8572 | — | — | Macro F1 0.8314 | High Risk recall 0.9018; weighted F1 0.8608 |

Binary test confusion matrix (actual rows, predicted columns): `[[1616, 170], [8, 216]]`. Per-class risk metrics, confusion matrices, CV results and plots are in `backend/models/evaluation_metrics.json` and `backend/models/evaluation/`. `backend/models/model_comparison.json` retains the prior binary Random Forest metrics as an archival same-split baseline. XGBoost raises flood recall and PR-AUC against that baseline, while its accuracy, precision, F1 and ROC-AUC are slightly lower. These comparisons inherit the provisional-label limitation.

## Setup (Windows PowerShell)

Python 3.10+, Node.js/npm, and Windows PowerShell are supported. From the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Frontend dependencies:

```powershell
cd frontend
npm.cmd install
Copy-Item .env.example .env
cd ..
```

## Train and run

Train and evaluate both XGBoost models from the root when the dataset or training code changes:

```powershell
python -m backend.train_model
```

Training writes `xgboost_flood_binary.json`, `xgboost_flood_risk.json`, `model_metadata.json`, `evaluation_metrics.json`, and evaluation plots under `backend/models/`; the dataset audit goes to `data/processed/`. The FastAPI server does not retrain on startup.

Start the backend in one terminal from the root:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Start Vite in another terminal from `frontend/`:

```powershell
npm.cmd run dev -- --host 127.0.0.1
```

Open [http://localhost:5173](http://localhost:5173). Swagger is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs), OpenAPI JSON at [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json), and health at [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health).

## API endpoints

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Backend, database, and model readiness |
| `GET /api/locations` | Bundled stations and coordinate lookup |
| `GET /api/weather` | Open-Meteo weather observations/forecast |
| `GET /api/rainfall` | Current, historical, and forecast precipitation |
| `GET /api/river-level` | River data availability; no authorized live gauge is configured |
| `POST /api/predict` | XGBoost binary and 3-class estimates; persists result and possible dashboard alert |
| `GET /api/predictions` | Saved prediction history |
| `GET /api/history` | Location-filtered historical chart data |
| `GET /api/alerts` | Stored dashboard notices |
| `POST /api/alerts` | Manual authenticated dashboard notice |
| `GET /api/model-status` | XGBoost availability and feature metadata |
| `POST /api/model/predict` | Alternate 3-class dataset model endpoint |

`POST /api/predict` accepts the five ordered input measurements, timestamp, selected location/coordinates, precipitation context and source provenance. It returns `floodOutcome`, `floodRiskLevel`, binary `floodProbability`, risk-class probabilities, input values, model version and any binary/risk disagreement warning. Probability is a model estimate, not guaranteed confidence. `backend/openapi.json` is the checked-in API contract.

## Environment variables

Root `.env` (copy from `.env.example`):

| Variable | Purpose | Default |
| --- | --- | --- |
| `DATABASE_PATH` | SQLite file | `./data/floodwatch.sqlite3` |
| `API_PROXY_TARGET` | Vite backend proxy | `http://127.0.0.1:8000` |
| `CORS_ORIGINS` | Allowed browser origins | localhost and 127.0.0.1 port 5173 |
| `ALERT_API_KEY` | Backend-only key for manual alerts | unset |
| `AUTO_DASHBOARD_ALERT_RISK_LEVEL` | Automatic alert threshold (0–2) | `2` |

`frontend/.env` supports `VITE_API_BASE_URL` (defaults to `/api`) and `VITE_DATA_REFRESH_INTERVAL_MS` (defaults to 300000). Open-Meteo's public endpoints do not require a key. Never put secrets in `VITE_` variables. Restart the relevant server after changing environment values.

## SQLite and migrations

The default database is `data/floodwatch.sqlite3`. Startup creates missing tables and additively adds model metadata columns; it does not delete existing rows. Prediction history stores the location, inputs, binary/risk results, probabilities, timestamp, model/version and provenance. `actual_outcome` is not inferred from model predictions. Alerts are deduplicated dashboard notices; email and SMS are not configured.

## Tests and build

From the project root:

```powershell
python -m pytest -q
```

From `frontend/`:

```powershell
npm.cmd run build
```

The test suite mocks external providers and isolates SQLite; it does not prove that Open-Meteo or a live gauge is currently reachable. For direct browser-to-FastAPI requests, set `VITE_API_BASE_URL=http://127.0.0.1:8000/api` and include the frontend origin in `CORS_ORIGINS`. Otherwise use Vite's `/api` proxy.

## Troubleshooting

- **Health is degraded / predictions return 503:** verify both XGBoost JSON files and `model_metadata.json` are present, then inspect `/api/model-status` and backend startup logs.
- **Weather or rainfall unavailable:** the backend needs outbound internet access to Open-Meteo; retry after provider/network recovery.
- **River data unavailable:** expected until a verified authorized gauge integration is configured. Bundled discharge values are simulated and cannot substitute for current water level.
- **Prediction form disabled:** select a location and provide all required fields. Humidity, discharge and soil moisture are not invented when readings are missing.
- **CORS/API error:** keep the Vite proxy at `/api`, verify backend port 8000, or configure matching `CORS_ORIGINS` and restart FastAPI.
- **Manual alert unauthorized/unavailable:** configure `ALERT_API_KEY` in the backend `.env`; never expose it to React.
