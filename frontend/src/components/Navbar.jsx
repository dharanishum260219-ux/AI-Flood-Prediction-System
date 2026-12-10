import { Activity, AlertTriangle, CloudRain, Database, LayoutDashboard, Map, Waves } from 'lucide-react';

export default function Navbar() {
  return <nav className="sidebar" aria-label="Main navigation">
    <a className="brand" href="#top"><span className="brand-icon"><Waves size={19} /></span><span>floodwatch<small>RESEARCH CONSOLE</small></span></a>
    <div className="nav-label">WORKSPACE</div>
    <a className="nav-item active" href="#top"><LayoutDashboard size={16} />Overview</a>
    <a className="nav-item" href="#weather"><CloudRain size={16} />Weather & rainfall</a>
    <a className="nav-item" href="#analysis"><Activity size={16} />Risk analysis</a>
    <a className="nav-item" href="#map"><Map size={16} />Map & locations</a>
    <a className="nav-item" href="#predictions"><Database size={16} />Predictions</a>
    <a className="nav-item" href="#alerts"><AlertTriangle size={16} />Alerts</a>
    <div className="side-foot"><span className="demo-label"><i /> PROTOTYPE MODE</span><p>For research and demonstration only. Not an official warning service.</p><div className="account"><b>FR</b><span>Flood research<small>Local workspace</small></span></div></div>
  </nav>;
}
