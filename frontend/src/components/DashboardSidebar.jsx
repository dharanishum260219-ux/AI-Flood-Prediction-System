import { Activity, AlertTriangle, BellRing, ChevronLeft, ChevronRight, CloudRain, History, Home, Info, LayoutDashboard, MapPin, Waves, X } from 'lucide-react';

const navigation = [
  ['home', 'Home', Home], ['dashboard', 'Main Dashboard', LayoutDashboard], ['prediction', 'Flood Prediction', Activity],
  ['weather', 'Live Weather', CloudRain], ['map', 'Flood Risk Map', MapPin], ['alerts', 'Warnings & Alerts', BellRing],
  ['history', 'History & Analytics', History], ['about', 'About System', Info],
];

export default function DashboardSidebar({ activePage, navigate, collapsed, mobileOpen, modelReady, databaseReady, onToggle, onClose }) {
  function follow(event, page) {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(page);
    onClose();
  }
  return <>
    <button className={`stitch-backdrop ${mobileOpen ? 'visible' : ''}`} type="button" aria-label="Close navigation" onClick={onClose} />
    <aside className={`stitch-sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}>
      <div>
        <div className="stitch-brand-row">
          <a href="/" className="stitch-brand" onClick={(event) => follow(event, 'home')}>
            <span className="stitch-brand-icon"><Waves size={20} /></span>
            <span className="stitch-brand-copy">HydroGuard AI<small>Early Warning System</small></span>
          </a>
          <button className="stitch-mobile-close" type="button" aria-label="Close navigation menu" onClick={onClose}><X size={18} /></button>
        </div>
        <nav className="stitch-nav" aria-label="Primary navigation">
          {navigation.map(([page, label, Icon]) => <a href={page === 'home' ? '/' : `/${page}`} key={page} className={activePage === page ? 'active' : ''} aria-current={activePage === page ? 'page' : undefined} title={collapsed ? label : undefined} onClick={(event) => follow(event, page)}>
            <Icon size={18} /><span>{label}</span>
          </a>)}
        </nav>
      </div>
      <div className="stitch-sidebar-foot">
        <div className="stitch-system-status">
          <span><i className={modelReady ? 'ready' : ''} />FastAPI + XGBoost {modelReady ? 'Ready' : 'Unavailable'}</span>
          <small><i className={databaseReady ? 'ready' : ''} />SQLite history {databaseReady ? 'Connected' : 'Unavailable'}</small>
        </div>
        <button className="stitch-collapse" type="button" onClick={onToggle} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
          {collapsed ? <ChevronRight size={16} /> : <><ChevronLeft size={16} /><span>Collapse Sidebar</span></>}
        </button>
      </div>
    </aside>
  </>;
}
