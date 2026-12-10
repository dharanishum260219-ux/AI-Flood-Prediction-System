# FloodWatch

FloodWatch is a demonstration flood monitoring dashboard for exploring rainfall, weather, river availability, flood risk predictions, historical charts, and dashboard alerts for locations in the bundled dataset. It combines a React and Vite frontend with a FastAPI backend, SQLite persistence, and pre-trained Random Forest models.

> **Important:** This is a research and software demonstration, not an operational flood forecasting or warning system. Its labels are provisional and predictions use same-day measurements. Do not use predictions or dashboard alerts for emergency decisions. Alert delivery is dashboard-only; email and SMS are not configured.

## Features

- Dashboard with location search, map, weather, rainfall and river information.
- Binary flood probability and three-level risk predictions.
- Prediction history, time-series charts, and threshold-triggered dashboard notifications.
- FastAPI endpoints documented through Swagger UI and an OpenAPI contract.
- SQLite storage for locations, predictions, observations, and alerts.
- Docker Compose configuration for running the frontend and backend together.

## Project layout

```text
backend/       FastAPI application, API routes, services, SQLite, and model artifacts
data/          Processed dataset and chronological train/validation/test splits
docs/          Architecture notes
frontend/      React dashboard and Vite configuration
ml/            Data preparation, splitting, training, evaluation, and prediction utilities
tests/         API, data, model, and frontend/backend flow tests
docker-compose.yml
```

## System architecture

The system has three main parts: the browser dashboard, the FastAPI service, and its data sources and SQLite store. The browser sends API requests through the Vite `/api` proxy during local development. The backend combines live weather provider responses with bundled location and river dataset records, runs the trained models for predictions, and stores observations and results for the dashboard's history views.

```mermaid
flowchart TB
    User([User]) --> UI[React dashboard<br/>Vite :5173]
    UI -->|Axios requests /api| Proxy[Vite development proxy]
    Proxy -->|HTTP| API[FastAPI application<br/>:8000]

    subgraph Sources[Data sources]
        Forecast[Open-Meteo Forecast API]
        Archive[Open-Meteo Historical API]
        Dataset[Bundled processed location and river dataset]
        Models[Bundled Random Forest models<br/>binary + three-class]
    end

    API -->|weather and forecast rainfall| Forecast
    API -->|historical rainfall| Archive
    API -->|location and river records| Dataset
    API -->|prediction inputs| Models
    API <-->|save and read observations, predictions,<br/>history, locations, and alerts| DB[(SQLite database)]

    API -->|JSON responses| Proxy
    Proxy --> UI
    UI --> Dashboard[Cards, charts, map,<br/>prediction history, alerts]
```

### How a dashboard refresh works

1. The React dashboard requests locations and dashboard data from the API. While the page is visible, it refreshes data every five minutes by default; the interval can be configured in `frontend/.env.example`.
2. Vite forwards `/api` requests to FastAPI. In a deployed setup the frontend can use a configured API base URL instead.
3. FastAPI reads location and river records from the bundled dataset. Weather and rainfall routes request current, forecast, or historical data from Open-Meteo. Successful observations are saved to SQLite with source and provenance information.
4. For a prediction, the API validates the submitted measurements, passes the five ordered model features to the binary and three-class Random Forest artifacts, and returns the flood probability and risk level. It saves the prediction and may create a deduplicated dashboard alert for high risk.
5. The dashboard renders the responses. History endpoints read saved records from SQLite for charts and prediction history.

### Component responsibilities and data limits

| Component | Responsibility |
| --- | --- |
| `frontend/src/` | React dashboard, map, cards, charts, polling, and API client. |
| `frontend/vite.config.js` | Forwards development `/api` traffic to the backend. |
| `backend/api/` | FastAPI routes for health, locations, weather, rainfall, river data, predictions, history, and alerts. |
| `backend/services/` | Open-Meteo requests, prediction persistence, history queries, and dashboard alert creation. |
| `backend/models/` | Binary flood classifier and three-class risk classifier loaded by the API. |
| `backend/database/` | SQLite schema, connections, and shared persistence helpers. |
| `data/` | Processed observations and chronological model training splits. |

Weather and rainfall can use live Open-Meteo data. The river route currently reports bundled dataset discharge as simulated; it does not connect to a live gauge feed or provide water levels or verified thresholds. The model labels are provisional and same-day measurements are used, so the prediction is a demonstration output rather than a validated forecast or official warning. Alerts are stored for display in the dashboard; email and SMS delivery are not configured.

## Requirements

- Python 3.10 or newer (the backend Docker image uses Python 3.12).
- Node.js and npm (the frontend Docker image uses Node.js 22).
- Docker Desktop with Docker Compose, if using the container setup.

## Run locally

### 1. Start the backend

From the repository root, create and activate a virtual environment, then install the backend dependencies:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

Copy `.env.example` to `.env` if you want to customize settings. The defaults work for local development. Start the API from the repository root:

```powershell
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

### 2. Start the frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). The frontend uses the same-origin `/api` proxy by default; `frontend/.env.example` documents the frontend settings.

## Run with Docker Compose

From the repository root:

```sh
docker compose up --build
```

Open `http://localhost:5173` for the dashboard and `http://localhost:8000/docs` for the API docs. Stop the services with `docker compose down`. The Compose configuration stores the SQLite database in the `floodwatch_data` named volume.

## Configuration

Copy `.env.example` to `.env` in the repository root to override backend settings:

| Variable | Purpose | Default |
| --- | --- | --- |
| `DATABASE_PATH` | SQLite database file | `./data/floodwatch.sqlite3` |
| `API_PROXY_TARGET` | Backend target used by the Vite proxy | `http://127.0.0.1:8000` |
| `ALERT_API_KEY` | Optional key for protected alert operations | Empty |
| `AUTO_DASHBOARD_ALERT_RISK_LEVEL` | Risk level at which prediction dashboard alerts are created | `2` |

The frontend settings in `frontend/.env.example` are `VITE_API_BASE_URL` (default `/api`) and `VITE_DATA_REFRESH_INTERVAL_MS` (default `300000`, or five minutes; minimum `30000`).

## API overview

All application endpoints are under `/api` unless noted. See `/docs` for request and response schemas.

| Endpoint | Description |
| --- | --- |
| `GET /` | API identity and documentation links |
| `GET /api/health` | Backend, model, and database readiness |
| `GET /api/locations` | Search bundled dataset locations; accepts `query`, or a `latitude` and `longitude` pair |
| `GET /api/weather` | Weather observations for a location |
| `GET /api/rainfall` | Rainfall observations for a location |
| `GET /api/river-level` | Bundled river/discharge records; live gauge levels are unavailable |
| `POST /api/predict` | Generate and store a dashboard flood prediction |
| `GET /api/predictions` | List saved predictions; supports `limit` and `offset` |
| `GET /api/history` | Location-filtered chart history |
| `GET /api/alerts` | List dashboard notifications |
| `GET /api/model-status` | Three-class model availability and metadata |
| `POST /api/model/predict` | Predict a risk category from the trained dataset model inputs |

Weather and rainfall data are retrieved through Open-Meteo services. Provider connectivity is needed for live weather responses; prediction and historical dataset features use the bundled data and model artifacts.

## Data and models

The API uses the pre-existing binary model in `backend/models/flood_random_forest.joblib` and the three-class model in `backend/models/flood_risk_level_random_forest.joblib`. The three-class model can be rebuilt from the supplied chronological splits with:

```sh
python -m backend.train_risk_model
```

The training and preprocessing utilities under `ml/` and `backend/` support dataset preparation, chronological splitting, model training, and evaluation. Review the scripts and their input requirements before running a pipeline step; some preparation steps generate or overwrite files under `data/`.

The bundled dataset labels are provisional. Dataset-derived predictions are marked simulated, and a model output is not a verified flood event. The project has no verified river-level thresholds or configured external warning delivery.

## Tests

Install the development requirements and run the test suite from the repository root:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest
```

Weather provider calls are mocked in the API tests; the suite does not require live Open-Meteo connectivity.
