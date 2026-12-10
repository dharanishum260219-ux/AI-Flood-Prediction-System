import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, Database, Menu, RefreshCw, Search, ShieldAlert } from 'lucide-react';
import DashboardSidebar from '../components/DashboardSidebar.jsx';
import DashboardKpiCard from '../components/DashboardKpiCard.jsx';
import WeatherCard from '../components/WeatherCard.jsx';
import RainfallCard from '../components/RainfallCard.jsx';
import RiverLevelCard from '../components/RiverLevelCard.jsx';
import FloodPrediction from '../components/FloodPrediction.jsx';
import PredictionHistory from '../components/PredictionHistory.jsx';
import AlertPanel from '../components/AlertPanel.jsx';
import HomePage from './HomePage.jsx';
import PredictionPage from './PredictionPage.jsx';
import WeatherPage from './WeatherPage.jsx';
import MapPage from './MapPage.jsx';
import AlertsPage from './AlertsPage.jsx';
import HistoryPage from './HistoryPage.jsx';
import AboutPage from './AboutPage.jsx';
import { getAlerts, getChartHistory, getHealth, getLocations, getPredictions, getRainfall, getRiverLevel, getWeather } from '../services/api.js';

const FloodMap = lazy(() => import('../components/FloodMap.jsx'));
const RainfallTrendChart = lazy(() => import('../components/historical/RainfallTrendChart.jsx'));
const RiverLevelTrendChart = lazy(() => import('../components/historical/RiverLevelTrendChart.jsx'));
const FloodRiskProbabilityChart = lazy(() => import('../components/historical/FloodRiskProbabilityChart.jsx'));
const HistoricalPredictionsChart = lazy(() => import('../components/historical/HistoricalPredictionsChart.jsx'));
const PredictionComparisonChart = lazy(() => import('../components/historical/PredictionComparisonChart.jsx'));
const refreshSetting = Number(import.meta.env.VITE_DATA_REFRESH_INTERVAL_MS);
const REFRESH_MS = Number.isFinite(refreshSetting) && refreshSetting >= 30000 ? refreshSetting : 300000;
const riskNames = ['Low Risk', 'Medium Risk', 'High Risk'];
const pageTitles = { home: 'Home', dashboard: 'Main Dashboard', prediction: 'Flood Prediction', weather: 'Live Weather Monitoring', map: 'Flood Risk Map', alerts: 'Early Warning & Alerts', history: 'Prediction History & Analytics', about: 'About & Architecture' };

function formatValue(value, digits = 1) {
  return value == null || !Number.isFinite(Number(value)) ? 'Unavailable' : Number(value).toFixed(digits);
}

function SectionHeading({ title, subtitle, action }) {
  const headingId = title === 'Rainfall & River Trends' ? 'trends-heading' : title === 'Current Conditions & Prediction' ? 'conditions' : undefined;
  return <div className="stitch-section-heading"><div><h2 id={headingId}>{title}</h2><p>{subtitle}</p></div>{action}</div>;
}

export default function Dashboard({ activePage = 'dashboard', navigate = () => {} }) {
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
  const [query, setQuery] = useState('');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mapStyle, setMapStyle] = useState('street');
  const locationSnapshot = useRef('');
  const previousFeatureSignature = useRef(null);
  const weatherSnapshot = useRef(null);
  const rainfallSnapshot = useRef(null);

  const location = locations.find((item) => item.locationId === selectedId) || null;
  const apiReady = health?.status === 'ok';
  const currentRiver = riverReadings.find((item) => item.location === location?.name);
  const measuredRiver = currentRiver?.available && currentRiver.waterLevelM != null && !currentRiver.provenance?.isSimulated ? currentRiver : null;
  const selectedPredictions = useMemo(() => predictions.filter((item) => item.location === location?.name
    || (item.latitude != null && item.longitude != null && location
      && Math.abs(item.latitude - location.latitude) < 0.001 && Math.abs(item.longitude - location.longitude) < 0.001)), [predictions, location]);
  const latestPrediction = selectedPredictions[0] || null;
  const visibleLocations = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase();
    return locations.filter((item) => !normalized || `${item.name} ${item.river || ''} ${item.basin || ''} ${item.dhmStation || ''}`.toLocaleLowerCase().includes(normalized));
  }, [locations, query]);
  const stationOptions = useMemo(() => location && !visibleLocations.some((item) => item.locationId === selectedId)
    ? [location, ...visibleLocations] : visibleLocations, [location, selectedId, visibleLocations]);

  async function loadOverview(isRefresh = false) {
    if (isRefresh) setRefreshing(true); else setLoading(true);
    const [healthResult, locationsResult, predictionsResult, alertsResult] = await Promise.allSettled([getHealth(), getLocations(), getPredictions(20), getAlerts(50)]);
    setOverviewError(healthResult.status === 'rejected' ? healthResult.reason.message : '');
    setHealth(healthResult.status === 'fulfilled' ? healthResult.value : null);
    if (locationsResult.status === 'fulfilled') {
      const rows = locationsResult.value;
      setLocations(rows);
      setSelectedId((current) => current && rows.some((item) => item.locationId === current) ? current : rows[0]?.locationId || '');
      setErrors((current) => ({ ...current, locations: '' }));
    } else setErrors((current) => ({ ...current, locations: locationsResult.reason.message }));
    if (predictionsResult.status === 'fulfilled') setPredictions(predictionsResult.value);
    else setErrors((current) => ({ ...current, predictions: predictionsResult.reason.message }));
    if (alertsResult.status === 'fulfilled') setAlerts(alertsResult.value);
    else setErrors((current) => ({ ...current, alerts: alertsResult.reason.message }));
    setLoading(false);
    setRefreshing(false);
  }

  useEffect(() => { loadOverview(); }, []);

  async function loadChartHistory(locationId) {
    setChartLoading(true);
    try { setChartHistory(await getChartHistory(locationId)); setChartError(''); }
    catch (error) { setChartError(error.message); }
    finally { setChartLoading(false); }
  }

  useEffect(() => {
    if (!location) { setChartHistory(null); setChartLoading(false); return undefined; }
    let active = true;
    let inFlight = false;
    if (locationSnapshot.current !== location.locationId) {
      locationSnapshot.current = location.locationId;
      previousFeatureSignature.current = null;
      weatherSnapshot.current = null;
      rainfallSnapshot.current = null;
      setChartHistory(null); setChartError(''); setChartLoading(true);
      setWeather(null); setRainfall(null); setRiverReadings([]);
      setErrors((current) => ({ ...current, weather: '', rainfall: '', river: '' }));
    }

    async function refreshSelectedData() {
      if (!active || inFlight) return;
      inFlight = true;
      const [weatherResult, rainfallResult, riverResult] = await Promise.allSettled([
        getWeather(location.latitude, location.longitude), getRainfall(location.latitude, location.longitude, 7), getRiverLevel(location.name),
      ]);
      if (!active) { inFlight = false; return; }
      const nextWeather = weatherResult.status === 'fulfilled' ? weatherResult.value : weatherSnapshot.current;
      const nextRainfall = rainfallResult.status === 'fulfilled' ? rainfallResult.value : rainfallSnapshot.current;
      weatherSnapshot.current = nextWeather; rainfallSnapshot.current = nextRainfall;
      if (weatherResult.status === 'fulfilled') setWeather(nextWeather);
      if (rainfallResult.status === 'fulfilled') setRainfall(nextRainfall);
      if (riverResult.status === 'fulfilled') setRiverReadings(riverResult.value);
      setErrors((current) => ({
        ...current,
        weather: weatherResult.status === 'rejected' ? weatherResult.reason.message : '',
        rainfall: rainfallResult.status === 'rejected' ? rainfallResult.reason.message : '',
        river: riverResult.status === 'rejected' ? riverResult.reason.message : '',
      }));
      const today = new Date().toISOString().slice(0, 10);
      const dailyRain = nextRainfall?.forecast?.find((item) => item.date === today)?.rainMm;
      if (nextWeather && nextRainfall) {
        const signature = JSON.stringify([dailyRain ?? null, nextWeather.temperatureMeanC ?? null]);
        if (previousFeatureSignature.current !== null && previousFeatureSignature.current !== signature) setDataVersion((value) => value + 1);
        previousFeatureSignature.current = signature;
      }
      const [historyResult, predictionsResult, alertsResult] = await Promise.allSettled([getChartHistory(location.locationId), getPredictions(20), getAlerts(50)]);
      if (active) {
        if (historyResult.status === 'fulfilled') { setChartHistory(historyResult.value); setChartError(''); }
        else setChartError(historyResult.reason.message);
        if (predictionsResult.status === 'fulfilled') setPredictions(predictionsResult.value);
        if (alertsResult.status === 'fulfilled') setAlerts(alertsResult.value);
        setChartLoading(false); setLastUpdatedAt(new Date());
      }
      inFlight = false;
    }
    refreshSelectedData();
    const timer = window.setInterval(() => { if (document.visibilityState !== 'hidden') refreshSelectedData(); }, REFRESH_MS);
    return () => { active = false; window.clearInterval(timer); };
  }, [location?.locationId, refreshIndex]);

  function refreshDashboard() { return loadOverview(true).then(() => setRefreshIndex((value) => value + 1)); }
  function handlePrediction(prediction) {
    setPredictions((current) => [prediction, ...current.filter((item) => item.predictionId !== prediction.predictionId)].slice(0, 20));
    if (location) loadChartHistory(location.locationId);
    getAlerts(50).then(setAlerts).catch((error) => setErrors((current) => ({ ...current, alerts: error.message })));
  }

  function renderActivePage() {
    if (activePage === 'home') return <HomePage health={health} locations={locations} predictions={predictions} lastUpdatedAt={lastUpdatedAt} navigate={navigate} />;
    if (activePage === 'prediction') return <PredictionPage location={location} weather={weather} rainfall={rainfall} modelReady={Boolean(health?.modelReady)} dataVersion={dataVersion} onPrediction={handlePrediction} />;
    if (activePage === 'weather') return <WeatherPage location={location} weather={weather} rainfall={rainfall} riverReading={currentRiver} errors={errors} lastUpdatedAt={lastUpdatedAt} />;
    if (activePage === 'map') return <MapPage FloodMap={FloodMap} locations={locations} selectedId={selectedId} onSelect={setSelectedId} predictions={predictions} riverReadings={riverReadings} mapStyle={mapStyle} onMapStyleChange={setMapStyle} />;
    if (activePage === 'alerts') return <AlertsPage alerts={alerts} loading={loading} error={errors.alerts} />;
    if (activePage === 'history') return <HistoryPage predictions={predictions} loading={loading} chartHistory={chartHistory} chartLoading={chartLoading} chartError={chartError} RainfallTrendChart={RainfallTrendChart} RiverLevelTrendChart={RiverLevelTrendChart} FloodRiskProbabilityChart={FloodRiskProbabilityChart} HistoricalPredictionsChart={HistoricalPredictionsChart} PredictionComparisonChart={PredictionComparisonChart} />;
    if (activePage === 'about') return <AboutPage />;

    return <>
      {loading && <div className="stitch-state-banner info" role="status">Connecting to the FloodWatch API and loading station data…</div>}
      {!loading && overviewError && <div className="stitch-state-banner error" role="alert"><AlertTriangle size={17} /><span><b>FastAPI is unavailable.</b> {overviewError}</span><button type="button" onClick={refreshDashboard}>Retry</button></div>}
      {!loading && !locations.length && !overviewError && <div className="stitch-state-banner error" role="status">{errors.locations || 'No monitoring stations were returned by the API.'}</div>}
      <section className="stitch-kpi-grid" aria-label="Current flood conditions">
        <DashboardKpiCard kind="temperature" label="Temperature" value={formatValue(weather?.temperatureC)} unit="°C" note={weather?.observedAt ? `Observed ${new Date(weather.observedAt).toLocaleTimeString()}` : 'No current observation'} badge={weather?.provenance?.dataType?.toUpperCase() || 'UNAVAILABLE'} />
        <DashboardKpiCard kind="humidity" label="Humidity" value={formatValue(weather?.relativeHumidityMeanPct, 0)} unit="%" note="Relative humidity" badge={weather?.provenance?.dataType?.toUpperCase() || 'UNAVAILABLE'} />
        <DashboardKpiCard kind="rainfall" label="Current Rainfall" value={formatValue(rainfall?.currentPrecipitationMm)} unit="mm" note="Current precipitation" badge={rainfall?.provenance?.dataType?.toUpperCase() || 'UNAVAILABLE'} />
        <DashboardKpiCard kind="river" label="River Water Level" value={measuredRiver ? formatValue(measuredRiver.waterLevelM, 2) : 'Unavailable'} unit={measuredRiver ? 'm' : ''} note={measuredRiver?.observedAt ? `Observed ${new Date(measuredRiver.observedAt).toLocaleTimeString()}` : 'No authorized live gauge'} badge={measuredRiver ? 'MEASURED' : 'UNAVAILABLE'} />
        <DashboardKpiCard kind="probability" label="Flood Probability" value={latestPrediction ? (latestPrediction.floodProbability * 100).toFixed(1) : '—'} unit={latestPrediction ? '%' : ''} note={latestPrediction ? `${latestPrediction.model || 'XGBoost'} estimate` : 'Run a prediction to calculate'} badge={latestPrediction ? 'MODEL ESTIMATE' : 'NO RESULT'} risk={riskKey} />
        <DashboardKpiCard kind="prediction" label="AI Prediction" value={floodOutcome} unit="" note={latestPrediction ? `Saved ${new Date(latestPrediction.createdAt).toLocaleTimeString()}` : 'No prediction saved'} badge={latestPrediction ? <><span className="risk-dot" />{riskNames[latestPrediction.floodRiskLevel] || 'Risk unavailable'}</> : 'AWAITING INPUTS'} risk={riskKey} />
      </section>
      <section className="stitch-section" aria-labelledby="trends-heading"><SectionHeading title="Rainfall & River Trends" subtitle={`${conditionTitle} · Historical measurements retrieved from the backend database.`} action={<span className="stitch-source-badge"><Database size={13} /> SQLite HISTORY</span>} />
        <div className="stitch-trends-alerts"><div className="stitch-trend-grid" id="history">
          <Suspense fallback={<div className="stitch-loading-card">Loading rainfall chart…</div>}><RainfallTrendChart records={chartHistory?.rainfall || []} loading={chartLoading} /></Suspense>
          <Suspense fallback={<div className="stitch-loading-card">Loading river chart…</div>}><RiverLevelTrendChart records={chartHistory?.riverLevels || []} loading={chartLoading} /></Suspense>
          {chartError && <p className="stitch-chart-error" role="status">Could not load historical chart data: {chartError}</p>}
        </div><div id="alerts" className="stitch-alert-wrap"><AlertPanel alerts={alerts} loading={loading} error={errors.alerts} /></div></div>
      </section>
      <section className="stitch-section" id="map"><SectionHeading title="Flood Risk Map" subtitle="Select a station marker to update the dashboard location. Saved model results appear on markers." action={<span className="stitch-source-badge"><span className="stitch-status-dot" />{locations.length} STATIONS</span>} />
        <Suspense fallback={<div className="stitch-loading-card stitch-map-fallback">Loading interactive map…</div>}><FloodMap locations={locations} selectedId={selectedId} onSelect={setSelectedId} predictions={predictions} riverReadings={riverReadings} tileStyle={mapStyle} onTileStyleChange={setMapStyle} /></Suspense>
      </section>
      <section className="stitch-section" id="prediction"><SectionHeading title="Current Conditions & Prediction" subtitle={`${conditionTitle} · Provider source and unavailable readings are shown explicitly.`} />
        <div className="stitch-conditions-grid"><WeatherCard weather={weather} error={errors.weather} /><RainfallCard rainfall={rainfall} error={errors.rainfall} /><RiverLevelCard reading={currentRiver} error={errors.river} /><FloodPrediction key={location?.locationId || 'no-location'} location={location} weather={weather} rainfall={rainfall} modelReady={Boolean(health?.modelReady)} dataVersion={dataVersion} onPrediction={handlePrediction} /></div>
      </section>
      <section className="stitch-section"><SectionHeading title="Prediction History" subtitle="Saved model results from SQLite; these remain provisional estimates." /><PredictionHistory predictions={predictions} loading={loading} /></section>
    </>;
  }

  const floodOutcome = latestPrediction ? (latestPrediction.floodOutcome === 1 ? 'FLOOD' : 'NO FLOOD') : '—';
  const riskKey = latestPrediction ? ['low', 'medium', 'high'][latestPrediction.floodRiskLevel] : '';
  const conditionTitle = location ? `${location.name}${location.river ? ` · ${location.river}` : ''}` : 'Selected station';

  return <div className={`stitch-app ${sidebarCollapsed ? 'nav-collapsed' : ''}`} id="top">
    <DashboardSidebar activePage={activePage} navigate={navigate} collapsed={sidebarCollapsed} mobileOpen={mobileNavOpen} modelReady={Boolean(health?.modelReady)} databaseReady={Boolean(health?.databaseReady)} onToggle={() => setSidebarCollapsed((value) => !value)} onClose={() => setMobileNavOpen(false)} />
    <div className="stitch-main">
      <header className="stitch-topbar">
        <div className="stitch-topbar-title"><button className="stitch-menu-button" type="button" aria-label="Open navigation menu" onClick={() => setMobileNavOpen(true)}><Menu size={20} /></button><h1>{pageTitles[activePage] || pageTitles.dashboard}</h1></div>
        <div className="stitch-topbar-actions"><span className={`stitch-source-badge ${apiReady ? 'connected' : ''}`}><Database size={14} />{loading ? 'Connecting to API' : apiReady ? 'FastAPI Connected' : 'FastAPI Unavailable'}</span><button className="stitch-primary-button" type="button" onClick={() => navigate(activePage === 'prediction' ? 'dashboard' : 'prediction')}><ShieldAlert size={15} />{activePage === 'prediction' ? 'View Dashboard' : 'Predict Flood'}</button></div>
      </header>

      <main className="stitch-content">
        <section className="stitch-toolbar" id="station-toolbar" aria-label="Station selection and connection status">
          <label className="stitch-search"><Search size={16} /><input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search district or river basin…" aria-label="Search monitoring location" /></label>
          <select aria-label="Select monitoring station" value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={!visibleLocations.length}>
            {stationOptions.map((item) => <option key={item.locationId} value={item.locationId}>{item.name}{item.river ? ` — ${item.river}` : ''}{item.basin ? ` (${item.basin})` : ''}</option>)}
            {!stationOptions.length && <option value="">No matching stations</option>}
          </select>
          <span className="stitch-updated">Last updated: <b>{lastUpdatedAt ? lastUpdatedAt.toLocaleString() : 'Waiting for provider data'}</b></span>
          <button className="stitch-refresh-button" type="button" onClick={refreshDashboard} disabled={refreshing} aria-label="Refresh dashboard"><RefreshCw size={15} className={refreshing ? 'spin' : ''} /><span>{refreshing ? 'Refreshing' : 'Refresh'}</span></button>
        </section>

        {renderActivePage()}
        <footer className="stitch-footer" id="about"><b>HYDROGUARD AI · RESEARCH PROTOTYPE</b><span>Model estimates are not validated forecasts or official government warnings. Follow local authorities.</span></footer>
      </main>
    </div>
  </div>;
}
