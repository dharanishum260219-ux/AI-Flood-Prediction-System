import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Activity, AlertTriangle, ArrowUpRight, Bell, BrainCircuit, CloudRain, Database, MapPin, Radio, RefreshCw, ShieldAlert, SlidersHorizontal, Waves, Wind } from 'lucide-react';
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
const CONSOLE_TABS = [
  ['brief', 'Operations brief', Activity], ['prediction', 'XGBoost prediction', BrainCircuit],
  ['forecast', 'Rainfall forecast', CloudRain], ['history', 'Prediction history', Database],
  ['alerts', 'Alerts', Bell], ['model', 'Model info', SlidersHorizontal],
];

function shown(value, digits = 1) {
  return value == null || !Number.isFinite(Number(value)) ? 'Unavailable' : Number(value).toFixed(digits);
}

function RiskName({ level }) {
  return ['Low Risk', 'Medium Risk', 'High Risk'][level] || 'Risk unavailable';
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
  const [leftView, setLeftView] = useState('alerts');
  const [rightView, setRightView] = useState('brief');
  const [activeConsole, setActiveConsole] = useState('brief');
  const [consoleOpen, setConsoleOpen] = useState(true);
  const [mapStyle, setMapStyle] = useState('street');
  const previousFeatureSignature = useRef(null);
  const locationSnapshot = useRef('');
  const weatherSnapshot = useRef(null);
  const rainfallSnapshot = useRef(null);

  const location = locations.find((item) => item.locationId === selectedId) || null;
  const apiReady = health?.status === 'ok';
  const currentRiver = riverReadings.find((item) => item.location === location?.name);
  const latestPrediction = predictions.find((item) => item.location === location?.name
    || (item.latitude != null && item.longitude != null && location
      && Math.abs(item.latitude - location.latitude) < 0.001 && Math.abs(item.longitude - location.longitude) < 0.001));
  const selectedAlerts = alerts.filter((item) => !location || item.location === location.name);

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
        if (previousFeatureSignature.current !== null && previousFeatureSignature.current !== signature) setDataVersion((version) => version + 1);
        previousFeatureSignature.current = signature;
      }

      const [historyResult, predictionsResult, alertsResult] = await Promise.allSettled([
        getChartHistory(location.locationId), getPredictions(20), getAlerts(50),
      ]);
      if (active) {
        if (historyResult.status === 'fulfilled') { setChartHistory(historyResult.value); setChartError(''); }
        else setChartError(historyResult.reason.message);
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
    return () => { active = false; window.clearInterval(timer); };
  }, [location?.locationId, refreshIndex]);

  function handlePrediction(prediction) {
    setPredictions((current) => [prediction, ...current.filter((item) => item.predictionId !== prediction.predictionId)].slice(0, 20));
    if (location) loadChartHistory(location.locationId);
    getAlerts(50).then(setAlerts).catch((error) => setErrors((current) => ({ ...current, alerts: error.message })));
  }

  function openConsole(tab) {
    setActiveConsole(tab);
    setConsoleOpen(true);
    window.setTimeout(() => document.getElementById('ops-console')?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }), 0);
  }

  function renderConsoleContent() {
    if (activeConsole === 'prediction') return <FloodPrediction key={location?.locationId || 'no-location'} location={location} weather={weather} rainfall={rainfall} modelReady={Boolean(health?.modelReady)} dataVersion={dataVersion} onPrediction={handlePrediction} />;
    if (activeConsole === 'history') return <>
      <PredictionHistory predictions={predictions} loading={loading} />
      {chartError && <div className="inline-error" role="status">Historical chart data could not be loaded: {chartError}</div>}
      <Suspense fallback={<div className="inline-status">Loading database history…</div>}><section className="historical-charts-grid" aria-label="Historical prediction charts">
        <FloodRiskProbabilityChart records={chartHistory?.predictions || []} loading={chartLoading} />
        <HistoricalPredictionsChart records={chartHistory?.predictions || []} loading={chartLoading} />
        <PredictionComparisonChart records={chartHistory?.predictions || []} loading={chartLoading} />
      </section></Suspense>
    </>;
    if (activeConsole === 'alerts') return <AlertPanel alerts={alerts} loading={loading} error={errors.alerts} />;
    if (activeConsole === 'forecast') return <div className="console-forecast-grid">
      <section className="console-surface"><div className="console-surface-title"><CloudRain size={16} /><div><b>Rainfall history and forecast</b><small>Historical and forecast values are kept separate.</small></div></div>
        {rainfall ? <RainfallTimeline history={rainfall.history} forecast={rainfall.forecast} /> : <p className="empty-state">{errors.rainfall || 'Rainfall data is loading.'}</p>}
      </section>
      <Suspense fallback={<div className="inline-status">Loading historical charts…</div>}><RainfallTrendChart records={chartHistory?.rainfall || []} loading={chartLoading} /><RiverLevelTrendChart records={chartHistory?.riverLevels || []} loading={chartLoading} /></Suspense>
    </div>;
    if (activeConsole === 'model') return <div className="model-console-grid">
      <section className="console-surface model-summary"><div className="console-surface-title"><BrainCircuit size={17} /><div><b>XGBoost prediction pipeline</b><small>{health?.modelReady ? 'Backend reports the models are ready.' : 'Model service is unavailable.'}</small></div><span className={`system-chip ${health?.modelReady ? 'good' : 'warn'}`}>{health?.modelReady ? 'READY' : 'OFFLINE'}</span></div>
        <p>Two separately trained classifiers provide Flood / No Flood and Low / Medium / High Risk outputs. Results are estimates based on provisional dataset labels.</p><div className="model-target-list"><span><b>Binary target</b><small>Flood_Outcome · 0 No Flood / 1 Flood</small></span><span><b>Risk target</b><small>Flood_Risk_Level · 0 Low / 1 Medium / 2 High</small></span></div>
      </section>
      <section className="console-surface"><div className="console-surface-title"><Database size={16} /><div><b>Ordered model inputs</b><small>Inputs must use the training units.</small></div></div><ol className="feature-list"><li>Rainfall <small>mm</small></li><li>Mean temperature <small>°C</small></li><li>Relative humidity <small>%</small></li><li>River discharge <small>m³/s · not water level</small></li><li>Soil moisture (0–100 cm) <small>m³/m³</small></li></ol><p className="model-limitation-note">The label origin and forecast horizon are undocumented. High Risk is identical to the Flood class in the dataset.</p></section>
    </div>;
    return <div className="console-brief-grid">
      <section className="console-surface"><div className="console-surface-title"><Radio size={16} /><div><b>Selected station</b><small>Provider readings for the current location</small></div></div>
        {location ? <div className="brief-location"><strong>{location.name}</strong><span>{location.river || 'River unavailable'} · {location.basin || 'Basin unavailable'}</span><small>{location.latitude.toFixed(4)}, {location.longitude.toFixed(4)} · elevation {location.elevationM == null ? 'unavailable' : `${location.elevationM} m`}</small></div> : <p className="empty-state">Select a station to see its conditions.</p>}
        <div className="brief-reading-grid"><div><Wind size={14} /><span>Temperature</span><b>{shown(weather?.temperatureC)} °C</b><small>{weather?.provenance?.dataType || 'unavailable'}</small></div><div><CloudRain size={14} /><span>Precipitation</span><b>{shown(rainfall?.currentPrecipitationMm)} mm</b><small>{rainfall?.provenance?.dataType || 'unavailable'}</small></div><div><Activity size={14} /><span>Humidity</span><b>{shown(weather?.relativeHumidityMeanPct, 0)}%</b><small>{weather?.provenance?.dataType || 'unavailable'}</small></div><div><Waves size={14} /><span>River gauge</span><b>{currentRiver?.available && currentRiver?.waterLevelM != null ? `${shown(currentRiver.waterLevelM, 2)} m` : 'Unavailable'}</b><small>{currentRiver?.available ? currentRiver?.provenance?.dataType : 'no live gauge'}</small></div></div>
      </section>
      <section className="console-surface"><div className="console-surface-title"><ShieldAlert size={16} /><div><b>Latest saved model result</b><small>Prediction history for this station</small></div></div>
        {latestPrediction ? <div className="brief-prediction"><span className={`risk-result-badge risk-${latestPrediction.floodRiskLevel}`}><RiskName level={latestPrediction.floodRiskLevel} /></span><b>{(latestPrediction.floodProbability * 100).toFixed(1)}% estimated flood probability</b><small>{latestPrediction.floodOutcome === 1 ? 'Flood predicted' : 'No Flood predicted'} · {new Date(latestPrediction.createdAt).toLocaleString()}</small></div> : <p className="empty-state">No saved prediction for this station. Run an XGBoost prediction in the console below.</p>}
        <div className="model-limitation-note">Research prototype. Model outputs are not official warnings or emergency advice.</div>
      </section>
    </div>;
  }

  return <div className="ops-app" id="top">
    <header className="ops-header">
      <a className="ops-brand" href="#top"><span className="ops-brand-mark"><Waves size={19} /></span><span>FLOODWATCH<small>HYDROLOGY OPERATIONS CONSOLE</small></span></a>
      <label className="ops-station-picker"><i /><select aria-label="Select monitoring station" value={selectedId} onChange={(event) => setSelectedId(event.target.value)} disabled={!locations.length}>
        {locations.map((item) => <option key={item.locationId} value={item.locationId}>{item.name} · {item.river || 'station'}</option>)}
      </select><span className="station-picker-custom">STATION</span></label>
      <div className="ops-live-strip"><span className="live-strip-label">LIVE READINGS <small>PROVIDER DATA</small></span><span><Wind size={14} /> {shown(weather?.temperatureC)}°C</span><span><CloudRain size={14} /> {shown(rainfall?.currentPrecipitationMm)} mm</span><span><Waves size={14} /> {currentRiver?.available && currentRiver.waterLevelM != null ? `${shown(currentRiver.waterLevelM, 2)} m` : 'Gauge unavailable'}</span></div>
      <button className="ops-sync" type="button" onClick={() => loadOverview(true).then(() => setRefreshIndex((value) => value + 1))} disabled={refreshing}><RefreshCw size={14} className={refreshing ? 'spin' : ''} />{refreshing ? 'SYNCING' : 'SYNC LIVE'}</button>
      <span className={`ops-api-status ${apiReady ? 'online' : ''}`}><i />API {apiReady ? 'ONLINE' : 'OFFLINE'}</span>
      <button className="ops-alert-button" type="button" onClick={() => openConsole('alerts')}><AlertTriangle size={14} /> ALERTS <b>{alerts.length}</b></button>
    </header>

    {!loading && overviewError && <div className="ops-error" role="alert"><b>Could not connect to the FloodWatch API.</b><span>{overviewError}</span><button type="button" onClick={() => loadOverview(true)}>Retry connection</button></div>}
    {!loading && !locations.length && <div className="ops-error" role="alert">{errors.locations || 'No monitoring stations are available from the API.'}</div>}
    <div className="ops-prototype-banner"><AlertTriangle size={15} /><span><b>Research prototype · not an official warning</b><small>Model labels are provisional. Follow official local authorities for safety instructions.</small></span><a href="https://hydrology.gov.np/" target="_blank" rel="noreferrer">Official DHM ↗</a><small className="ops-sync-time">{lastUpdatedAt ? `Synced ${lastUpdatedAt.toLocaleTimeString()}` : 'Awaiting provider readings'}</small></div>

    <section className="ops-workspace" aria-label="Flood monitoring workspace">
      <aside className="ops-rail ops-left-rail">
        <div className="ops-rail-tabs"><button type="button" className={leftView === 'alerts' ? 'active' : ''} onClick={() => setLeftView('alerts')}><Bell size={13} /> Alerts <b>{alerts.length}</b></button><button type="button" className={leftView === 'stations' ? 'active' : ''} onClick={() => setLeftView('stations')}><MapPin size={13} /> Stations</button></div>
        {leftView === 'alerts' ? <div className="ops-rail-content">
          <div className="ops-provider-card"><div className="ops-provider-head"><i className={weather || rainfall ? 'provider-live' : ''} /><span>WEATHER & RAINFALL</span><small>{weather?.provenance?.dataSource || rainfall?.provenance?.dataSource || 'OPEN-METEO'}</small></div><div className="ops-provider-metrics"><div><small>TEMPERATURE</small><b>{shown(weather?.temperatureC)}<em>°C</em></b></div><div><small>RAINFALL NOW</small><b>{shown(rainfall?.currentPrecipitationMm)}<em>mm</em></b></div><div><small>HUMIDITY</small><b>{shown(weather?.relativeHumidityMeanPct, 0)}<em>%</em></b></div><div><small>RIVER LEVEL</small><b className="rail-unavailable">{currentRiver?.available && currentRiver.waterLevelM != null ? `${shown(currentRiver.waterLevelM, 2)} m` : 'Unavailable'}</b></div></div><small className="provider-time">{weather?.observedAt ? `Observed ${new Date(weather.observedAt).toLocaleString()}` : 'Provider timestamps shown when available'}</small></div>
          <div className="rail-section-heading"><span>RECENT DASHBOARD ALERTS</span><small>{selectedAlerts.length} FOR STATION</small></div>
          {selectedAlerts.length ? selectedAlerts.slice(0, 8).map((alert) => <button type="button" className="ops-alert-card" key={alert.alertId} onClick={() => openConsole('alerts')}><span className="alert-severity"><AlertTriangle size={12} />{['LOW', 'MEDIUM', 'HIGH'][alert.riskLevel] || 'NOTICE'}</span><b>{alert.location}</b><span>{alert.message}</span><small>{new Date(alert.createdAt).toLocaleString()}</small></button>) : <p className="ops-empty">{errors.alerts || (loading ? 'Loading alert feed…' : 'No saved dashboard alerts for this station.')}</p>}
        </div> : <div className="ops-rail-content"><label className="ops-station-search"><MapPin size={13} /><span>Choose a station from the map or list</span></label>{locations.map((item) => <button type="button" key={item.locationId} className={`ops-station-row ${item.locationId === selectedId ? 'selected' : ''}`} onClick={() => setSelectedId(item.locationId)}><i /><span><b>{item.name}</b><small>{item.river || 'River unavailable'} · {item.basin || 'Basin unavailable'}</small></span><ArrowUpRight size={13} /></button>)}</div>}
      </aside>

      <section className="ops-map-column" id="map">
        <div className="ops-map-heading"><div><span><i /> MONITORING MAP</span><h1>{location?.name || 'Flood monitoring map'}</h1><small>{location ? `${location.river || 'River unavailable'} · ${location.basin || 'Basin unavailable'} · ${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)}` : 'Select a station to view its map and readings.'}</small></div><div className="ops-map-state"><i />{latestPrediction ? `${['LOW', 'MEDIUM', 'HIGH'][latestPrediction.floodRiskLevel] || 'UNKNOWN'} RISK` : 'NO SAVED RESULT'}</div></div>
        <Suspense fallback={<div className="ops-map-loading">Loading interactive station map…</div>}><FloodMap locations={locations} selectedId={selectedId} onSelect={setSelectedId} predictions={predictions} riverReadings={riverReadings} tileStyle={mapStyle} onTileStyleChange={setMapStyle} /></Suspense>
      </section>

      <aside className="ops-rail ops-right-rail">
        <div className="ops-rail-tabs ops-right-tabs">{[['brief', 'Brief'], ['priorities', 'Predictions'], ['zone', 'Station']].map(([key, label]) => <button type="button" key={key} className={rightView === key ? 'active' : ''} onClick={() => setRightView(key)}>{label}</button>)}</div>
        {rightView === 'brief' && <div className="ops-rail-content"><div className="right-risk-head"><i className={latestPrediction ? `risk-mark risk-${latestPrediction.floodRiskLevel}` : ''} /><div><small>SELECTED STATION STATUS</small><b>{latestPrediction ? `${['LOW', 'MEDIUM', 'HIGH'][latestPrediction.floodRiskLevel] || 'UNKNOWN'} RISK` : 'AWAITING PREDICTION'}</b></div></div><p className="ops-brief-copy">{latestPrediction ? `${latestPrediction.floodOutcome === 1 ? 'Flood predicted' : 'No Flood predicted'} with an estimated probability of ${(latestPrediction.floodProbability * 100).toFixed(1)}%. This is a model estimate from the latest saved result.` : 'No prediction has been saved for this location. Run the XGBoost model using available station measurements.'}</p><div className="right-stat-list"><div><span>Current temperature</span><b>{shown(weather?.temperatureC)}°C</b></div><div><span>Current precipitation</span><b>{shown(rainfall?.currentPrecipitationMm)} mm</b></div><div><span>Relative humidity</span><b>{shown(weather?.relativeHumidityMeanPct, 0)}%</b></div><div><span>River water level</span><b>{currentRiver?.available && currentRiver.waterLevelM != null ? `${shown(currentRiver.waterLevelM, 2)} m` : 'Unavailable'}</b></div></div><button type="button" className="ops-text-action" onClick={() => openConsole('prediction')}>Open XGBoost prediction <ArrowUpRight size={13} /></button></div>}
        {rightView === 'priorities' && <div className="ops-rail-content"><div className="rail-section-heading"><span>RECENT MODEL RESULTS</span><small>{predictions.length} SAVED</small></div>{predictions.filter((item) => !location || item.location === location.name).slice(0, 10).map((item) => <div className="ops-result-row" key={item.predictionId}><i className={`risk-mark risk-${item.floodRiskLevel}`} /><span><b><RiskName level={item.floodRiskLevel} /></b><small>{item.floodOutcome === 1 ? 'Flood' : 'No Flood'} · {(item.floodProbability * 100).toFixed(1)}%</small></span><time>{new Date(item.createdAt).toLocaleTimeString()}</time></div>)}{!predictions.some((item) => !location || item.location === location.name) && <p className="ops-empty">No saved model results for this station.</p>}</div>}
        {rightView === 'zone' && <div className="ops-rail-content"><div className="rail-section-heading"><span>STATION INFORMATION</span><small>DATASET</small></div>{location ? <><div className="zone-detail"><small>LOCATION</small><b>{location.name}</b></div><div className="zone-detail"><small>RIVER / BASIN</small><b>{location.river || 'Unavailable'} · {location.basin || 'Unavailable'}</b></div><div className="zone-detail"><small>COORDINATES</small><b>{location.latitude.toFixed(5)}, {location.longitude.toFixed(5)}</b></div><div className="zone-detail"><small>ELEVATION</small><b>{location.elevationM == null ? 'Unavailable' : `${location.elevationM} m`}</b></div></> : <p className="ops-empty">Select a station to inspect its metadata.</p>}<div className="model-limitation-note">The configured river feed does not provide an authorized live gauge. Discharge and water level are different measurements.</div></div>}
      </aside>
    </section>

    <section className={`ops-console ${consoleOpen ? '' : 'minimized'}`} id="ops-console">
      <div className="ops-console-nav"><b><Activity size={14} /> OPERATIONS CONSOLE</b>{CONSOLE_TABS.map(([key, label, Icon]) => <button type="button" key={key} className={activeConsole === key ? 'active' : ''} onClick={() => { setActiveConsole(key); setConsoleOpen(true); }}><Icon size={13} />{label}</button>)}<button className="ops-console-toggle" type="button" onClick={() => setConsoleOpen((open) => !open)}>{consoleOpen ? 'MINIMIZE −' : 'EXPAND +'}</button></div>
      {consoleOpen && <div className="ops-console-body">{renderConsoleContent()}</div>}
    </section>
    <footer className="ops-footer">FLOODWATCH · RESEARCH PROTOTYPE <span>Model estimates do not replace official flood warnings.</span></footer>
  </div>;
}
