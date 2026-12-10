import { AlertTriangle } from 'lucide-react';

const riskNames = ['Low Risk', 'Medium Risk', 'High Risk'];

export default function AlertPanel({ alerts = [], loading = false, error = '' }) {
  return <article className="panel" id="alerts">
    <div className="data-panel-title"><div className="data-panel-icon"><AlertTriangle size={15} /></div><div><h3>Recent alerts</h3><p>Dashboard-only notices; provisional model results are not official warnings.</p></div></div>
    {alerts.length ? <div className="alert-list">{alerts.map((alert) => <div className="alert-row" key={alert.alertId}>
      <span className="alert-mark"><AlertTriangle size={14} /></span>
      <div><b>{alert.location} · {riskNames[alert.riskLevel] || 'Risk alert'}</b><p>{alert.message}</p><time>{new Date(alert.createdAt).toLocaleString()}</time></div>
      <span className="source-tag">DASHBOARD</span>
    </div>)}</div> : <p className="empty-state">{error || (loading ? 'Loading alert history...' : 'No alerts have been stored.')}</p>}
  </article>;
}
