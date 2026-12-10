# AI-Based Flood Risk Prediction and Early Warning System

FloodWatch is a research dashboard built with React and Vite, FastAPI, SQLite, and bundled Random Forest models. It displays locations, weather, rainfall, river data availability, predictions, saved history, and dashboard notices.

> **Research prototype:** Model labels are provisional and predictions use same-day measurements. They are not validated forecasts, official warnings, or emergency guidance. Follow official local authorities. No live river gauge feed or email/SMS delivery is configured.

## Project structure

    backend/
      api/                 FastAPI routes: health, locations, weather, rainfall, river, prediction, history, alerts
      app/main.py          FastAPI app, CORS, model loading, OpenAPI setup
      database/            SQLite schema, connections, persistence
      models/              Binary and three-class Random Forest artifacts and metrics
      schemas/             Pydantic request/response models
      services/            Open-Meteo client, history, dashboard alert logic
      main.py              Uvicorn compatibility entry point
    data/
      raw/flood_data.csv   Bundled station/river demonstration observations
      processed/           Cleaned data, features, labels, preprocessing reports
      splits/              Chronological training, validation, and test CSV data
    docs/                  Architecture notes
    frontend/
      src/components/      Dashboard cards, map, prediction form, history, alerts, charts
      src/pages/            React app and dashboard
      src/services/api.js  Centralized Axios API client
      vite.config.js       Vite server and FastAPI proxy
      .env.example         Frontend environment example
    ml/                    Data preparation, splitting, training, evaluation utilities
    tests/                 API, OpenAPI, database, model, and integration tests
    docker-compose.yml     Frontend/backend containers
    requirements-dev.txt   Backend and test dependencies

## Request flow

React calls the centralized Axios client using VITE_API_BASE_URL (default /api). Vite forwards /api requests to FastAPI at http://127.0.0.1:8000. FastAPI validates request data with Pydantic, calls Open-Meteo for weather and rainfall, reads stations and demonstration river data from the bundled CSV, runs the trained Random Forest models, and stores observations and predictions in SQLite. The dashboard reads prediction history, alerts, and chart history from the API.

Local addresses: Vite at http://localhost:5173; FastAPI at http://127.0.0.1:8000. CORS permits both localhost:5173 and 127.0.0.1:5173 for direct browser requests.

## System architecture

The browser reaches FastAPI through the Vite development proxy. FastAPI reads the bundled station data, requests weather and rainfall from Open-Meteo, runs the two Random Forest artifacts for predictions, and stores observations, predictions, history, and dashboard alerts in SQLite.

```mermaid
flowchart TB
    User([User]) --> UI[React dashboard<br/>Vite :5173]
    UI -->|Axios /api requests| Proxy[Vite development proxy]
    Proxy -->|HTTP| API[FastAPI<br/>127.0.0.1:8000]
    subgraph Sources[Data and model sources]
        Forecast[Open-Meteo Forecast API]
        Archive[Open-Meteo Historical API]
        Dataset[Bundled station and river CSV]
        Models[Binary and three-class<br/>Random Forest artifacts]
    end
    API -->|Current weather and forecast| Forecast
    API -->|Historical rainfall| Archive
    API -->|Locations and simulated discharge| Dataset
    API -->|Prediction features| Models
    API <-->|Observations, predictions, history,<br/>locations and alerts| DB[(SQLite)]
    API -->|JSON responses| Proxy
    Proxy --> UI
    UI --> Dashboard[Map, weather, rainfall,<br/>prediction and alert views]
```

The map and location selector choose a station. Weather and rainfall refresh from Open-Meteo; river availability and station metadata come from the bundled dataset. Prediction requests use the five ordered model features below. Successful results are persisted, then history and alert routes provide saved values to the dashboard. The river feed is not live, and model outputs use provisional labels.

## Prerequisites

- Python 3.10 or newer (Docker uses Python 3.12).
- Node.js and npm (Docker uses Node.js 22).
- Docker Desktop and Compose for the container option.

## Local setup (Windows PowerShell)

Open two terminals in the repository root.

### Backend terminal

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements-dev.txt
    Copy-Item .env.example .env
    python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

Swagger UI: http://127.0.0.1:8000/docs.

### Frontend terminal

    cd frontend
    npm.cmd install
    Copy-Item .env.example .env
    npm.cmd run dev -- --host 127.0.0.1

Open http://localhost:5173. npm.cmd works around PowerShell blocking the npm.ps1 script wrapper. Leave both services running while using the app.

## Docker Compose

From the repository root run:

    docker compose up --build

Compose uses the same browser/API addresses and persists SQLite in the floodwatch_data volume at /app/runtime. The volume does not cover /app/data, so it cannot hide the bundled CSV. docker compose down stops the services while keeping the data volume; docker compose down -v also deletes that database volume.

## Environment configuration

Copy the example files to local .env files. Real .env files are ignored by Git; do not commit credentials.

### Repository root .env

| Variable | Purpose | Default |
| --- | --- | --- |
| DATABASE_PATH | SQLite file | ./data/floodwatch.sqlite3 |
| API_PROXY_TARGET | Vite proxy's backend target | http://127.0.0.1:8000 |
| CORS_ORIGINS | Allowed direct browser origins, comma-separated | http://localhost:5173,http://127.0.0.1:5173 |
| ALERT_API_KEY | Backend-only secret for manual POST /api/alerts | Empty; manual alert route is disabled until set |
| AUTO_DASHBOARD_ALERT_RISK_LEVEL | Minimum automatic alert class (0, 1, or 2) | 2 (High Risk) |

Open-Meteo's public forecast/archive endpoints need no API key. The backend makes these requests with an 8-second timeout and reports provider/network errors as unavailable data. Alert secrets must remain on the backend and be sent as X-API-Key; never expose them through a VITE_ variable.

### frontend/.env

| Variable | Purpose | Default |
| --- | --- | --- |
| VITE_API_BASE_URL | API base; /api uses Vite's proxy | /api |
| VITE_DATA_REFRESH_INTERVAL_MS | Dashboard refresh interval (minimum 30000 ms) | 300000 (5 minutes) |

Restart Vite after changing variables. To call FastAPI directly from the browser, use VITE_API_BASE_URL=http://127.0.0.1:8000/api and include the exact frontend origin in CORS_ORIGINS.

## API endpoints

The live schema is at /docs; the checked-in contract is backend/openapi.json.

| Method and path | Purpose |
| --- | --- |
| GET /api/health | Backend, database, and model readiness (ok or degraded) |
| GET /api/locations | Bundled stations; optional query or paired coordinates |
| GET /api/weather?latitude=…&longitude=… | Current weather/daily values from Open-Meteo Forecast |
| GET /api/rainfall?latitude=…&longitude=… | Current, historical, and forecast precipitation from Open-Meteo |
| GET /api/river-level | Bundled discharge records, marked simulated; no live water level |
| POST /api/predict | Binary flood and three-class risk result; saved to SQLite and may create a dashboard notice |
| GET /api/predictions?limit=20&offset=0 | Saved predictions |
| GET /api/history?locationId=… | Per-location rainfall, measured river-level, and prediction series |
| GET /api/alerts | Dashboard notices |
| POST /api/alerts | Authenticated, deduplicated high-risk notice (X-API-Key) |
| GET /api/model-status | Three-class model state and metadata |
| POST /api/model/predict | Alternate dataset-model endpoint with its own Pydantic request |

Frontend requests for health, locations, weather, rainfall, river, predictions, history, alerts, and prediction creation are centralized in frontend/src/services/api.js.

## Model inputs and outputs

POST /api/predict requires these numeric model features, in this order:

1. rainMm — rainfall in mm, non-negative.
2. temperatureMeanC — daily mean temperature in °C.
3. relativeHumidityMeanPct — 0–100%.
4. riverDischargeM3s — discharge in m³/s, non-negative; no live gauge is configured.
5. soilMoisture0To100cmM3m3 — 0–1 m³/m³.

FastAPI maps the request into the ordered feature names stored in the model artifacts and rejects incompatible features. The binary Random Forest returns floodOutcome (0 = No Flood, 1 = Flood) and its positive-class probability from predict_proba. A separate trained classifier returns floodRiskLevel (0 = Low Risk, 1 = Medium Risk, 2 = High Risk). The displayed percentage is the binary model probability, not the three-class model's confidence. Both outputs are demonstrations based on provisional labels.

The prediction request also requires a timestamp, coordinates, provenance, and precipitationMm. precipitationMm records current precipitation for context; it is separate from the five features passed to the classifiers. The UI sends these fields along with the selected station metadata.

Artifacts are in backend/models/. Rebuild the three-class artifact from supplied splits using python -m backend.train_risk_model; the binary artifact is also required by /api/predict.

## SQLite and alerts

Startup initializes missing tables and retains existing database records. Prediction rows include location, timestamp, inputs, flood result, risk level, and provenance. Dashboard notices are stored and deduplicated by location, risk class, and day. Email/SMS are reported as not configured and are not sent.

## Testing and production build

Run backend tests from the repository root with the virtual environment active:

    python -m pytest

Provider requests are mocked and SQLite is isolated per test. Build the frontend from frontend/:

    npm.cmd run build

## Troubleshooting

- **502/API network error:** Run both services. Check http://127.0.0.1:8000/api/health, confirm root API_PROXY_TARGET, and restart Vite after environment changes.
- **Health reports degraded:** Check /api/model-status, backend startup logs, and both model artifacts under backend/models/.
- **No station markers:** Ensure data/raw/flood_data.csv is present. It supplies /api/locations and is kept eligible for version control. Compose mounts the database volume at /app/runtime to preserve /app/data.
- **Weather/rainfall unavailable while health is OK:** These routes need outbound access to Open-Meteo; retry after network/provider recovery.
- **River level unavailable:** Expected until an authorized gauge source is configured. Dataset discharge is simulated, not a measured water level.
- **Prediction button disabled:** Select a station, ensure both model artifacts loaded, and provide all five required values. Humidity, discharge, and soil moisture are not silently invented.
- **CORS error:** Prefer the /api Vite proxy. For direct calls, add the exact origin to root CORS_ORIGINS and restart FastAPI.
- **Manual alert returns 503/401:** Configure a strong backend ALERT_API_KEY and send it as X-API-Key; never put it in frontend configuration.
