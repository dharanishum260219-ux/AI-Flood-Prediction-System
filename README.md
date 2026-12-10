# FloodWatch API

FastAPI backend and React/Vite demonstration dashboard for a flood-risk prototype. The CSV labels are provisional, model outputs are illustrative, and this project is not an official forecast or warning service.

## Project layout

```text
backend/
  api/                 FastAPI routers and dataset helpers
  app/main.py          application setup, model loading, local API entry point
  database/            SQLite connection and schema initialization
  models/              binary and three-class Random Forest artifacts
  schemas/api.py       OpenAPI request and response models
  services/            Open-Meteo client and history persistence
  openapi.json          API contract, OpenAPI 3.0.0
  train_model.py        existing binary model training pipeline
  train_risk_model.py   three-class model training pipeline
frontend/               React/Vite dashboard connected through Axios and the Vite API proxy
data/raw/               bundled CSV dataset
data/splits/            chronological training/validation/test splits
tests/                  API and contract tests
```

## Install and run

Requires Python 3.10 or newer.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `.env` and set a private, randomly generated `ALERT_API_KEY`. The key is read only by the backend and must not be added to React or committed to source control. The example file intentionally has no key value.

Train or refresh the three-class model from the existing training split, then start FastAPI:

```powershell
python -m backend.train_risk_model
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger UI: <http://127.0.0.1:8000/docs>. OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>.

Run the tests independently of the frontend:

```powershell
python -m pytest tests -q
```

## API operations

The checked-in contract is [backend/openapi.json](backend/openapi.json). It defines:

- `GET /api/health`
- `GET /api/locations`
- `GET /api/weather`
- `GET /api/rainfall`
- `GET /api/river-level`
- `POST /api/predict`
- `GET /api/predictions`
- `POST /api/alerts`
- `GET /api/alerts`

The existing `/api/model-status` and `/api/model/predict` endpoints remain as compatibility routes. The React dashboard uses Axios for the OpenAPI routes and `GET /api/history` for SQLite-backed chart series.

## Data, models, and providers

The binary Random Forest uses this exact feature order: `rain_mm`, `temperature_mean_c`, `relative_humidity_mean_pct`, `river_discharge_m3s`, `soil_moisture_0_100cm_m3m3`. `precipitation_mm` is a separate CSV field; the API never substitutes it for `rain_mm`. The three-class model predicts the source `Flood_Risk_Level` labels directly (0 low, 1 medium, 2 high). Both targets are provisional and outputs are marked with simulated provenance. The binary outcome is 0 no flood or 1 flood.

Open-Meteo Forecast API supplies current modeled conditions and forecast rainfall; its Historical Weather API supplies historical rainfall. These responses include provenance and provider failures return 503. River data in the bundled CSV is simulated discharge, not gauge level. No authorized DHM river feed is configured and no verified thresholds are present, so the river API reports level and threshold as unavailable.

Alerts are saved to SQLite. `POST /api/alerts` requires `X-API-Key`; the browser never receives this secret. High-risk predictions can create a deduplicated dashboard-only notice according to `AUTO_DASHBOARD_ALERT_RISK_LEVEL` (default `2`). Notices based on this provisional model are labeled as such. Email and SMS are not sent.

The dashboard refreshes weather, rainfall, river availability, prediction history, and notifications every five minutes while the page is visible. Set `VITE_DATA_REFRESH_INTERVAL_MS` in `frontend/.env.local` to change the interval (minimum 30 seconds). Once a prediction has been run with all required features, a changed daily rain or mean temperature value triggers a new prediction. User-supplied humidity, discharge, and soil-moisture inputs remain in place. River readings stay unavailable unless a live authorized feed is configured.

Start the frontend in another PowerShell window:

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Vite forwards `/api` to `http://127.0.0.1:8000` by default. The frontend uses the Axios base URL `/api`; set `VITE_API_BASE_URL` only when hosting the API at a different origin.

## Docker

Set `ALERT_API_KEY` in the host environment or `.env`, then run `docker compose up --build`. The backend trains the three-class model during image build. SQLite is stored in the `floodwatch_data` volume.

See [docs/architecture.md](docs/architecture.md) for module responsibilities and [backend/openapi.json](backend/openapi.json) for request and response details.
