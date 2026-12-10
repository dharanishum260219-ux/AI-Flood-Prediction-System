import { Activity, ArrowRight, CloudRain, Database, MapPin, RadioTower, ShieldAlert, Waves } from 'lucide-react';

const modules = [
  { page: 'prediction', title: 'Flood prediction', detail: 'Submit measured inputs to the existing XGBoost endpoint.', Icon: Activity },
  { page: 'map', title: 'Flood risk map', detail: 'Explore configured stations and saved prediction markers.', Icon: MapPin },
  { page: 'history', title: 'History & analytics', detail: 'Review prediction records and available database charts.', Icon: Database },
];

export default function HomePage({ health, locations = [], predictions = [], lastUpdatedAt, navigate }) {
  return <div className="hg-page-stack">
    <section className="hg-home-hero">
      <div className="hg-home-copy"><span className="hg-eyebrow"><RadioTower size={14} /> HYDROLOGICAL MONITORING</span>
        <h2>AI-Based Flood Risk Prediction and Early Warning System</h2>
        <p>Review weather and rainfall observations, inspect monitoring locations, and request a model-based flood estimate from the connected backend.</p>
        <div className="hg-home-actions"><button type="button" className="hg-action-primary" onClick={() => navigate('prediction')}><ShieldAlert size={16} />Predict Flood <ArrowRight size={15} /></button><button type="button" className="hg-action-secondary" onClick={() => navigate('dashboard')}>View Dashboard</button></div>
      </div>
      <div className="hg-status-board" aria-label="System connection status">
        <div className="hg-status-board-title">System connections <small>{lastUpdatedAt ? `Updated ${lastUpdatedAt.toLocaleTimeString()}` : 'Checking services'}</small></div>
        <div className="hg-status-line"><i className={health?.status === 'ok' ? 'online' : ''} /><span>FastAPI backend</span><b>{health?.status === 'ok' ? 'Connected' : 'Unavailable'}</b></div>
        <div className="hg-status-line"><i className={health?.modelReady ? 'online' : ''} /><span>XGBoost models</span><b>{health?.modelReady ? 'Ready' : 'Unavailable'}</b></div>
        <div className="hg-status-line"><i className={health?.databaseReady ? 'online' : ''} /><span>SQLite history</span><b>{health?.databaseReady ? 'Connected' : 'Unavailable'}</b></div>
        <div className="hg-status-line"><i className={locations.length ? 'online' : ''} /><span>Configured stations</span><b>{locations.length}</b></div>
      </div>
    </section>

    <div className="hg-prototype-note"><ShieldAlert size={16} /><span><b>Research prototype</b> Model labels are provisional. Results are not validated forecasts or official emergency warnings.</span></div>

    <section className="hg-page-section"><div className="hg-section-title"><div><h2>Monitoring pipeline</h2><p>Current data flow in this application.</p></div></div>
      <div className="hg-pipeline-grid">
        <article><span><CloudRain size={18} /></span><small>01 · OBSERVATIONS</small><h3>Weather & rainfall</h3><p>Weather and precipitation are requested from the configured Open-Meteo endpoints with source and time metadata.</p></article>
        <article><span><Activity size={18} /></span><small>02 · MODEL INFERENCE</small><h3>XGBoost classifiers</h3><p>Separate models estimate Flood / No Flood and Low / Medium / High Risk using the trained feature set.</p></article>
        <article><span><Database size={18} /></span><small>03 · HISTORY</small><h3>SQLite records</h3><p>Successful prediction responses and dashboard notices can be reviewed through the history pages.</p></article>
      </div>
    </section>

    <section className="hg-page-section"><div className="hg-section-title"><div><h2>System modules</h2><p>Open a module to work with the connected application data.</p></div></div>
      <div className="hg-module-grid">{modules.map(({ page, title, detail, Icon }) => <button type="button" key={page} className="hg-module-card" onClick={() => navigate(page)}><span><Icon size={18} /></span><b>{title}</b><small>{detail}</small><ArrowRight size={15} className="hg-module-arrow" /></button>)}</div>
    </section>
    <section className="hg-page-section hg-summary-strip"><span><Waves size={16} /> Saved predictions currently loaded</span><b>{predictions.length}</b></section>
  </div>;
}
