import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { AlertTriangle, ArrowUpRight, MapPin } from 'lucide-react';
import Navbar from '../components/Navbar.jsx';
import DashboardHeader from '../components/DashboardHeader.jsx';
import WeatherCard from '../components/WeatherCard.jsx';
import RainfallCard from '../components/RainfallCard.jsx';
import RiverLevelCard from '../components/RiverLevelCard.jsx';
import RainfallTimeline from '../components/RainfallTimeline.jsx';
import FloodPrediction from '../components/FloodPrediction.jsx';
import PredictionHistory from '../components/PredictionHistory.jsx';
import AlertPanel from '../components/AlertPanel.jsx';
import { getAlerts, getChartHistory, getHealth, getLocations, getPredictions, getRainfall, getRiverLevel, getWeather } from '../services/api.js';

const FloodMap = lazy(() => import('../components/FloodMap.jsx'));
const RainfallTrendChart = lazy(() => import('../components/historical/RainfallTrendChart.jsx'));
const RiverLevelTrendChart = lazy(() => import('../components/historical/RiverLevelTrendChart.jsx'));
const FloodRiskProbabilityChart = lazy(() => import('../components/historical/FloodRiskProbabilityChart.jsx'));
const HistoricalPredictionsChart = lazy(() => import('../components/historical/HistoricalPredictionsChart.jsx'));
const PredictionComparisonChart = lazy(() => import('../components/historical/PredictionComparisonChart.jsx'));
const configuredRefreshInterval = Number(import.meta.env.VITE_DATA_REFRESH_INTERVAL_MS);
const DATA_REFRESH_INTERVAL_MS = Number.isFinite(configuredRefreshInterval) && configuredRefreshInterval >= 30000
  ? configuredRefreshInterval : 300000;

function PanelTitle({ title, subtitle, action }) {
  return <div className="data-panel-title"><div className="data-panel-icon"><ArrowUpRight size={15} /></div><div><h3>{title}</h3><p>{subtitle}</p></div>{action}</div>;
}

export default function Dashboard() {
  const [health, setHealth] = useState(null);
  const [locations, setLocations] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [weather, setWeather] = useState(null);
  const [rainfall, setRainfall] = useState(null);
  const [riverReadings, setRiverReadings] = useState([]);
  const [errors, setErrors] = useState({});
  const [overviewError, setOverviewError] = useState('');
  const [predictions, setPredictions] = useState([]);
  const [chartHistory, setChartHistory] = useState(null);
  const [chartError, setChartError] = useState('');
  const [chartLoading, setChartLoading] = useState(false);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshIndex, setRefreshIndex] = useState(0);
  const [lastUpdatedAt, setLastUpdatedAt] = useState(null);
  const [dataVersion, setDataVersion] = useState(0);
  const previousFeatureSignature = useRef(null);
  const locationSnapshot = useRef('');
  const weatherSnapshot = useRef(null);
  const rainfallSnapshot = useRef(null);

  const location = locations.find((item) => item.locationId === selectedId) || null;
  const apiReady = health?.status === 'ok';

  async function loadOverview(isRefresh = false) {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    const [healthResult, locationsResult, predictionsResult, alertsResult] = await Promise.allSettled([
      getHealth(), getLocations(), getPredictions(20), getAlerts(50),
    ]);
    setOverviewError(healthResult.status === 'rejected' ? healthResult.reason.message : '');
    setHealth(healthResult.status === 'fulfilled' ? healthResult.value : null);
    if (locationsResult.status === 'fulfilled') {
      const rows = locationsResult.value;
      setLocations(rows);
      setSelectedId((current) => current && rows.some((item) => item.locationId === current) ? current : rows[0]?.locationId || '');
      setErrors((current) => ({ ...current, locations: '' }));
    } else setErrors((current) => ({ ...current, locations: locationsResult.reason.message }));
    if (predictionsResult.status === 'fulfilled') setPredictions(predictionsResult.value);
    if (alertsResult.status === 'fulfilled') setAlerts(alertsResult.value);
    setLoading(false);
    setRefreshing(false);
  }

  useEffect(() => { loadOverview(); }, []);

  async function loadChartHistory(locationId) {
    setChartLoading(true);
    try {
      const history = await getChartHistory(locationId);
      setChartHistory(history);
      setChartError('');
    } catch (error) {
      setChartError(error.message);
    } finally {
      setChartLoading(false);
    }
  }

  useEffect(() => {
    if (!location) {
      setChartHistory(null);
      setChartLoading(false);
      return undefined;
    }
    let active = true;
    let inFlight = false;
    if (locationSnapshot.current !== location.locationId) {
      locationSnapshot.current = location.locationId;
      previousFeatureSignature.current = null;
      weatherSnapshot.current = null;
      rainfallSnapshot.current = null;
      setChartHistory(null);
      setChartError('');
      setChartLoading(true);
      setWeather(null);
      setRainfall(null);
      setRiverReadings([]);
      setErrors((current) => ({ ...current, weather: '', rainfall: '', river: '' }));
    }

    async function refreshSelectedData() {
      if (inFlight || !active) return;
      inFlight = true;
      const [weatherResult, rainfallResult, riverResult] = await Promise.allSettled([
        getWeather(location.latitude, location.longitude),
        getRainfall(location.latitude, location.longitude, 7),
        getRiverLevel(location.name),
      ]);
      if (!active) { inFlight = false; return; }

      const nextWeather = weatherResult.status === 'fulfilled' ? weatherResult.value : weatherSnapshot.current;
      const nextRainfall = rainfallResult.status === 'fulfilled' ? rainfallResult.value : rainfallSnapshot.current;
      weatherSnapshot.current = nextWeather;
      rainfallSnapshot.current = nextRainfall;
      if (weatherResult.status === 'fulfilled') setWeather(nextWeather);
      if (rainfallResult.status === 'fulfilled') setRainfall(nextRainfall);
      if (riverResult.status === 'fulfilled') setRiverReadings(riverResult.value);
      setErrors((current) => ({
        ...current,
        weather: weatherResult.status === 'rejected' ? weatherResult.reason.message : '',
        rainfall: rainfallResult.status === 'rejected' ? rainfallResult.reason.message : '',
        river: riverResult.status === 'rejected' ? riverResult.reason.message : '',
      }));

      const currentDay = new Date().toISOString().slice(0, 10);
      const dailyRain = nextRainfall?.forecast?.find((item) => item.date === currentDay)?.rainMm;
      if (nextWeather && nextRainfall) {
        const signature = JSON.stringify([dailyRain ?? null, nextWeather.temperatureMeanC ?? null]);
        if (previousFeatureSignature.current !== null && previousFeatureSignature.current !== signature) {
          setDataVersion((version) => version + 1);
        }
        previousFeatureSignature.current = signature;
      }

      const [historyResult, predictionsResult, alertsResult] = await Promise.allSettled([
        getChartHistory(location.locationId), getPredictions(20), getAlerts(50),
      ]);
      if (active) {
        if (historyResult.status === 'fulfilled') {
          setChartHistory(historyResult.value);
          setChartError('');
        } else setChartError(historyResult.reason.message);
        if (predictionsResult.status === 'fulfilled') setPredictions(predictionsResult.value);
        if (alertsResult.status === 'fulfilled') setAlerts(alertsResult.value);
        setChartLoading(false);
        setLastUpdatedAt(new Date());
      }
      inFlight = false;
    }

    refreshSelectedData();
    const timer = window.setInterval(() => {
      if (document.visibilityState !== 'hidden') refreshSelectedData();
    }, DATA_REFRESH_INTERVAL_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [location?.locationId, refreshIndex]);

  function handlePrediction(prediction) {
    setPredictions((current) => [prediction, ...current.filter((item) => item.predictionId !== prediction.predictionId)].slice(0, 20));
    if (location) loadChartHistory(location.locationId);
    getAlerts(50).then(setAlerts).catch((error) => setErrors((current) => ({ ...current, alerts: error.message })));
  }

  const currentRiver = riverReadings.find((item) => item.location === location?.name);

  return <div className="app-shell">
    <Navbar />
    <main id="top">
      <DashboardHeader apiReady={apiReady} refreshing={refreshing} onRefresh={() => loadOverview(true).then(() => setRefreshIndex((value) => value + 1))} />
      <section className="heading">
        <div><div className="overline"><i />LIVE DATA <b>{health?.modelReady ? 'MODEL READY' : 'MODEL UNAVAILABLE'}</b></div><h1>Flood monitoring dashboard</h1><p>Weather and rainfall are loaded for the selected station.</p></div>
      </section>
      <div className="automatic-update-status" role="status"><span><i />AUTO UPDATE · {Math.round(DATA_REFRESH_INTERVAL_MS / 60000)} MIN</span><small>{lastUpdatedAt ? `Last checked ${lastUpdatedAt.toLocaleTimeString()}` : 'Loading latest provider data...'}</small></div>

      <div className="notice"><AlertTriangle size={17} /><div><b>Research prototype — not an official warning</b><span>Model labels are provisional. Predictions are not validated emergency guidance.</span></div><a href="https://hydrology.gov.np/" target="_blank" rel="noreferrer">Official DHM <ArrowUpRight size={13} /></a></div>

      <section className="section-head" id="weather"><div><h2>Choose a monitoring station</h2><p>Select a station here or directly on the map to load its readings and history.</p></div>
        <label className="station-select"><MapPin size={14} /><select aria-label="Select monitoring location" value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={!locations.length}>
          {locations.map((item) => <option key={item.locationId} value={item.locationId}>{item.name} · {item.river || 'station'}</option>)}
        </select></label>
      </section>
      {loading && <div className="inline-status">Connecting to FloodWatch APIs…</div>}
      {!loading && overviewError && <div className="inline-error api-connection-error" role="alert"><div><b>Could not connect to the FloodWatch API.</b><span>{overviewError}</span><small>For local development, start the backend with <code>python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000</code>, then refresh.</small></div><button type="button" onClick={() => loadOverview(true)}>Retry</button></div>}
      {!loading && !locations.length && <div className="inline-error">{errors.locations || 'No stations were returned by the locations API.'}</div>}

      <section className="section-head map-section-head"><div><h2>Monitoring station map</h2><p>Choose a marker to update the readings, prediction inputs, and history below.</p></div></section>
      <Suspense fallback={<div className="inline-status">Loading map…</div>}>
        <FloodMap locations={locations} selectedId={selectedId} onSelect={setSelectedId} predictions={predictions} riverReadings={riverReadings} />
      </Suspense>

      <section className="section-head current-conditions-head"><div><h2>Current conditions</h2><p>Provider, measurement time, and unavailable readings are clearly marked.</p></div></section>
      <section className="live-metrics">
        <WeatherCard weather={weather} error={errors.weather} />
        <RainfallCard rainfall={rainfall} error={errors.rainfall} />
        <RiverLevelCard reading={currentRiver} error={errors.river} />
        <article className="live-metric station-metric"><div className="live-metric-head"><span><MapPin size={14} /> LOCATION</span><span className="source-tag">DATASET</span></div>
          {location ? <><b className="station-name">{location.name}</b><p>{location.river} · {location.basin}</p><p>{location.latitude.toFixed(5)}, {location.longitude.toFixed(5)} · {location.elevationM ?? 'Unavailable'} m elevation</p></> : <p className="empty-state">Select a station to load its location.</p>}
        </article>
      </section>

      <section className="content-grid connected-grid">
        <article className="panel" id="rainfall-chart"><PanelTitle title="Rainfall history and forecast" subtitle="Historical and forecast daily values are shown separately." />
          {rainfall ? <RainfallTimeline history={rainfall.history} forecast={rainfall.forecast} /> : <p className="empty-state">{errors.rainfall || 'Rainfall data is loading.'}</p>}
        </article>
        <FloodPrediction key={location?.locationId || 'no-location'} location={location} weather={weather} rainfall={rainfall} modelReady={Boolean(health?.modelReady)} dataVersion={dataVersion} onPrediction={handlePrediction} />
      </section>

      <section className="content-grid history-grid">
        <PredictionHistory predictions={predictions} loading={loading} />
        <AlertPanel alerts={alerts} loading={loading} error={errors.alerts} />
      </section>

      <section className="section-head reports-head"><div><h2>Historical reports</h2><p>Charts use records retrieved from the backend SQLite database for the selected location.</p></div></section>
      {chartError && <div className="inline-error" role="status">Historical chart data could not be loaded: {chartError}</div>}
      <Suspense fallback={<div className="inline-status">Loading historical charts…</div>}>
        <section className="historical-charts-grid" aria-label="Historical flood charts">
          <RainfallTrendChart records={chartHistory?.rainfall || []} loading={chartLoading} />
          <RiverLevelTrendChart records={chartHistory?.riverLevels || []} loading={chartLoading} />
          <FloodRiskProbabilityChart records={chartHistory?.predictions || []} loading={chartLoading} />
          <HistoricalPredictionsChart records={chartHistory?.predictions || []} loading={chartLoading} />
          <PredictionComparisonChart records={chartHistory?.predictions || []} loading={chartLoading} />
        </section>
      </Suspense>

      <footer>FLOODWATCH · RESEARCH PROTOTYPE <span>Follow local authorities for safety information.</span></footer>
    </main>
  </div>;
}
