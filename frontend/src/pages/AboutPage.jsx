import { Activity, CloudRain, Database, Server, Waves } from 'lucide-react';

const layers = [
  { Icon: Waves, title: 'React + Vite frontend', text: 'Responsive interface, station selection, map, charts, and the centralized API client.' },
  { Icon: Server, title: 'FastAPI backend', text: 'Validates requests, serves observation routes, loads trained models, and exposes prediction/history endpoints.' },
  { Icon: Activity, title: 'XGBoost classifiers', text: 'Separate binary Flood / No Flood and three-class risk estimators use the project’s ordered feature set.' },
  { Icon: Database, title: 'SQLite history', text: 'Stores prediction and dashboard-notice records while preserving prior history.' },
];

export default function AboutPage() {
  return <div className="hg-page-stack">
    <section className="hg-page-heading"><div><span className="hg-eyebrow"><Waves size={14} /> SYSTEM OVERVIEW</span><h2>About & System Architecture</h2><p>AI-Based Flood Risk Prediction and Early Warning System.</p></div></section>
    <section className="hg-page-section hg-surface"><div className="hg-section-title"><div><h3>Project objectives</h3><p>Provide an auditable research workflow for environmental observations and provisional model outputs.</p></div></div>
      <ul className="hg-objectives"><li>Review available weather, rainfall, location, and river-gauge data with provenance.</li><li>Submit validated feature inputs to the existing XGBoost prediction API.</li><li>Store and retrieve model results and dashboard-only notices through SQLite.</li><li>Clearly distinguish missing measurements and provisional model estimates.</li></ul>
    </section>
    <section className="hg-page-section"><div className="hg-section-title"><div><h3>Application architecture</h3><p>Data flow implemented by this project.</p></div></div>
      <div className="hg-architecture-grid">{layers.map(({ Icon, title, text }, index) => <article key={title}><span className="hg-architecture-icon"><Icon size={18} /></span><small>LAYER {index + 1}</small><h4>{title}</h4><p>{text}</p></article>)}</div>
      <div className="hg-architecture-flow"><span>Open-Meteo + station inputs</span><b>→</b><span>React / Vite</span><b>→</b><span>FastAPI validation + XGBoost</span><b>→</b><span>SQLite + dashboard responses</span></div>
    </section>
    <section className="hg-page-section hg-surface"><div className="hg-section-title"><div><h3>Model inputs</h3><p>Ordered features used by the trained classifiers.</p></div></div><ol className="hg-feature-list"><li>Rainfall (<code>rain_mm</code>, mm)</li><li>Mean temperature (<code>temperature_mean_c</code>, °C)</li><li>Relative humidity (<code>relative_humidity_mean_pct</code>, %)</li><li>River discharge (<code>river_discharge_m3s</code>, m³/s; not water level)</li><li>Soil moisture, 0–100 cm (<code>soil_moisture_0_100cm_m3m3</code>, m³/m³)</li></ol></section>
    <div className="hg-prototype-note"><CloudRain size={16} /><span>Flood labels are provisional and their origin and forecast horizon are undocumented. Model results are not validated forecasts or substitutes for official government warnings. Live gauge readings and outbound emergency notifications are not configured.</span></div>
  </div>;
}
