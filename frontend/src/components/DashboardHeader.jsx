import { RefreshCw } from 'lucide-react';

export default function DashboardHeader({ apiReady, refreshing, onRefresh }) {
  return <header className="topbar">
    <span>Workspace <b>/</b> Flood monitoring</span>
    <div className="topbar-actions">
      <i className={apiReady ? 'online' : 'offline'} />
      <span>{apiReady ? 'API CONNECTED' : 'API UNAVAILABLE'}</span>
      <button className="nav-refresh" type="button" onClick={onRefresh} disabled={refreshing} aria-label="Refresh dashboard">
        <RefreshCw size={14} className={refreshing ? 'spin' : ''} />
      </button>
      <span className="user-badge">FR</span>
    </div>
  </header>;
}
