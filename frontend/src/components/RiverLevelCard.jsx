import { Waves } from 'lucide-react';

function Source({ value }) {
  if (!value) return null;
  const kind = value.dataType || 'unavailable';
  return <span className={`source-tag source-${kind}`} title={value.dataSource || ''}>
    {kind.toUpperCase()}{value.isSimulated ? ' · SIMULATED' : ''}
  </span>;
}

export default function RiverLevelCard({ reading, error }) {
  return <article className="live-metric river-metric">
    <div className="live-metric-head"><span><Waves size={14} /> RIVER GAUGE</span><Source value={reading?.provenance} /></div>
    <b className="unavailable-reading">{reading?.available && reading.waterLevelM != null ? `${Number(reading.waterLevelM).toFixed(2)} m` : 'Unavailable'}</b>
    <p>{reading?.unavailableReason || error || 'No authorized live gauge provider is configured.'}</p>
    {reading?.riverDischargeM3s != null && <p className="simulated-note">Discharge: {Number(reading.riverDischargeM3s).toFixed(2)} m³/s · {reading.provenance?.isSimulated ? 'simulated, not current' : 'measured'}</p>}
    {error && reading && <small className="refresh-warning">Latest availability check failed.</small>}
  </article>;
}
