import { Activity, CloudRain, Droplets, Gauge, Thermometer, Waves } from 'lucide-react';

const icons = { temperature: Thermometer, humidity: Droplets, rainfall: CloudRain, river: Waves, probability: Gauge, prediction: Activity };

export default function DashboardKpiCard({ kind, label, value, unit = '', note, badge, risk = '' }) {
  const Icon = icons[kind] || Activity;
  return <article className={`stitch-kpi ${risk ? `risk-${risk}` : ''}`}>
    <div className="stitch-kpi-head"><span>{label}</span><Icon size={17} aria-hidden="true" /></div>
    <div className="stitch-kpi-value">{value}{unit && value !== 'Unavailable' && value !== '—' && <small>{unit}</small>}</div>
    <div className="stitch-kpi-foot"><span className={`stitch-kpi-badge ${risk ? `risk-${risk}` : ''}`}>{badge}</span><small>{note}</small></div>
  </article>;
}
