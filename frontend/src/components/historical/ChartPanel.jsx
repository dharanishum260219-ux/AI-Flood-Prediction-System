export default function ChartPanel({ title, subtitle, emptyMessage, data, loading = false, children }) {
  return <article className="panel historical-chart-panel">
    <div className="data-panel-title"><div className="data-panel-icon">⌁</div><div><h3>{title}</h3><p>{subtitle}</p></div></div>
    {data.length ? <div className="historical-chart">{children}</div> : <p className="empty-state chart-empty">{loading ? 'Loading database history…' : emptyMessage}</p>}
  </article>;
}
