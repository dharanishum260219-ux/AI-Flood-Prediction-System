function display(value) {
  return value === null || value === undefined ? 'Unavailable' : `${Number(value).toFixed(1)} mm`;
}

function RainGroup({ title, records, forecast = false }) {
  return <div className="rain-chart-group">
    <h4>{title}</h4>
    {records.length ? records.map((record) => <div className="rain-row" key={`${forecast ? 'f' : 'h'}-${record.date}`}>
      <time>{record.date}</time>
      <div className={`rain-track ${forecast ? 'forecast-track' : ''}`}>
        {record.rainMm != null && <i style={{ width: `${Math.min(100, Math.max(2, Number(record.rainMm) * 2))}%` }} />}
      </div>
      <b>{display(record.rainMm)}</b>
    </div>) : <p className="empty-state">No {forecast ? 'forecast' : 'historical'} records.</p>}
  </div>;
}

export default function RainfallChart({ history = [], forecast = [] }) {
  return <div className="rainfall-timeline" aria-label="Daily rainfall chart">
    <RainGroup title="Historical rainfall" records={history.slice(-7)} />
    <RainGroup title="Forecast rainfall" records={forecast.slice(0, 7)} forecast />
  </div>;
}
