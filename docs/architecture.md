# System architecture

```mermaid
flowchart TB
  User([User]) --> UI[React dashboard<br/>Vite :5173]
  UI -->|Axios /api requests| Proxy[Vite development proxy]
  Proxy --> API[FastAPI<br/>127.0.0.1:8000]
  subgraph Inputs[Verified inputs and sources]
    Weather[Open-Meteo weather and rainfall]
    Stations[Bundled location and discharge CSV]
    Manual[Operator-supplied humidity, discharge, soil moisture]
  end
  subgraph Models[Trained models]
    Binary[XGBoost binary<br/>Flood_Outcome]
    Risk[XGBoost multiclass<br/>Flood_Risk_Level]
  end
  API --> Weather
  API --> Stations
  UI --> Manual
  API -->|validated, ordered features| Binary
  API -->|same ordered features| Risk
  API <-->|locations, observations, predictions, alerts| DB[(SQLite)]
  API -->|JSON and provenance| Proxy --> UI
```

## Data and prediction flow

React's Axios client calls the FastAPI routers through Vite's `/api` proxy. FastAPI validates requests with Pydantic, gets weather and rainfall from Open-Meteo, gets station metadata from the bundled CSV, and loads two native XGBoost JSON models at startup. It never retrains as part of server startup. Missing required model inputs are not fabricated.

The classifiers use these inputs in this exact order: `rain_mm`, `temperature_mean_c`, `relative_humidity_mean_pct`, `river_discharge_m3s`, `soil_moisture_0_100cm_m3m3`. The application reports binary output (0 No Flood, 1 Flood) and risk class (0 Low, 1 Medium, 2 High) independently. If they disagree, the response marks the inconsistency without rewriting either model output.

Successful predictions, feature values, risk probabilities, model version, timestamp and provenance are persisted to SQLite. The schema migration is additive and preserves pre-existing rows. History, map, alert and chart routes read from the same database. Alerts are dashboard-only, deduplicated notices; no email/SMS service is configured.

## Model and data limitations

The source CSV has 13,390 rows and five complete numeric model features. The labels are provisional; their origin and forecast horizon are undocumented. Binary Flood is exactly equivalent to risk class High in every row, so the outputs are not independently labelled ground truths. The risk Low/Medium definition is unknown. Test metrics therefore describe agreement with supplied labels, not validated flood forecasting performance.

The model feature `river_discharge_m3s` is discharge, not river water level. The bundled station/discharge data is demonstration/simulated data, not a current authorized gauge feed. Open-Meteo weather/rainfall are external provider observations/forecasts and retain provenance/timestamps. App results do not replace official emergency guidance.

## Main modules

- `backend/app/main.py`: CORS, routers, model metadata checks, XGBoost model loading and health-facing startup state.
- `backend/train_model.py`: dataset audit, chronological grouped CV, validation early stopping, parameter selection, dual model training, metrics, plots and native JSON artifacts.
- `backend/api/prediction.py`: ordered feature mapping, both model predictions, response provenance, persistence and alert handoff.
- `backend/database/`: SQLite schema, additive migrations and connections.
- `backend/services/`: Open-Meteo, history persistence and dashboard alert deduplication.
- `backend/openapi.json`: checked-in Swagger contract.
- `frontend/src/services/api.js`: centralized browser API client.
