import { CloudRain } from 'lucide-react';

function Source({ value }) {
  if (!value) return null;
  const kind = value.dataType || 'unavailable';
  return <span className={`source-tag source-${kind}`} title={value.dataSource || ''}>
    {kind.toUpperCase()}{value.isSimulated ? ' · SIMULATED' : ''}
  </span>;
}

function display(value) {
  return value === null || value === undefined ? 'Unavailable' : Number(value).toFixed(1);
}

export default function RainfallCard({ rainfall, error }) {
  return <article className="live-metric">
    <div className="live-metric-head"><span><CloudRain size={14} /> RAINFALL</span><Source value={rainfall?.provenance} /></div>
    {rainfall ? <>
      <b>{display(rainfall.currentPrecipitationMm)}<small>mm now</small></b>
      <p>{rainfall.accumulatedRainfallMm == null ? 'History unavailable' : `${display(rainfall.accumulatedRainfallMm)} mm in ${rainfall.history.length}-day history`}</p>
      <p>{rainfall.forecast.length} forecast days · historical and forecast data are separated</p>
      {error && <small className="refresh-warning">Latest refresh failed; showing the previous reading.</small>}
    </> : <p className="empty-state">{error || 'Rainfall data is loading…'}</p>}
  </article>;
}
