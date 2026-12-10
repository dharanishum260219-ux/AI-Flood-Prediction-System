import { Wind } from 'lucide-react';

function Source({ value }) {
  if (!value) return null;
  const kind = value.dataType || 'unavailable';
  return <span className={`source-tag source-${kind}`} title={value.dataSource || ''}>
    {kind.toUpperCase()}{value.isSimulated ? ' · SIMULATED' : ''}
  </span>;
}

function valueOrUnavailable(value, digits = 1) {
  return value === null || value === undefined ? 'Unavailable' : Number(value).toFixed(digits);
}

export default function WeatherCard({ weather, error }) {
  return <article className="live-metric">
    <div className="live-metric-head"><span><Wind size={14} /> WEATHER</span><Source value={weather?.provenance} /></div>
    {weather ? <>
      <b>{valueOrUnavailable(weather.temperatureC)}<small>°C</small></b>
      <p>{weather.conditions || 'Conditions unavailable'} · daily mean {valueOrUnavailable(weather.temperatureMeanC)}°C</p>
      <p>Humidity {valueOrUnavailable(weather.relativeHumidityMeanPct, 0)}% · {weather.observedAt ? new Date(weather.observedAt).toLocaleString() : ''}</p>
      {error && <small className="refresh-warning">Latest refresh failed; showing the previous reading.</small>}
    </> : <p className="empty-state">{error || 'Weather data is loading…'}</p>}
  </article>;
}
