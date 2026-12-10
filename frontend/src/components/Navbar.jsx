import { Activity, AlertTriangle, CloudRain, Database, LayoutDashboard, Map, Waves } from 'lucide-react';
import { useEffect, useState } from 'react';

export default function Navbar() {
  const [activeSection, setActiveSection] = useState(window.location.hash.slice(1) || 'top');

  useEffect(() => {
    const sectionIds = ['top', 'weather', 'map', 'analysis', 'predictions', 'alerts'];
    const sections = sectionIds.map((id) => document.getElementById(id)).filter(Boolean);
    const observer = new IntersectionObserver((entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (visible) setActiveSection(visible.target.id);
    }, { rootMargin: '-15% 0px -70% 0px', threshold: [0, 0.2, 0.5] });
    sections.forEach((section) => observer.observe(section));
    return () => observer.disconnect();
  }, []);

  const link = (id, label, Icon) => <a
    className={`nav-item ${activeSection === id ? 'active' : ''}`}
    href={`#${id}`}
    aria-label={label}
    aria-current={activeSection === id ? 'location' : undefined}
    title={label}
    onClick={() => setActiveSection(id)}
  ><Icon size={16} />{label}</a>;

  return <nav className="sidebar" aria-label="Main navigation">
    <a className="brand" href="#top"><span className="brand-icon"><Waves size={19} /></span><span>floodwatch<small>RESEARCH CONSOLE</small></span></a>
    <div className="nav-label">WORKSPACE</div>
    {link('top', 'Overview', LayoutDashboard)}
    {link('weather', 'Weather & rainfall', CloudRain)}
    {link('map', 'Map & locations', Map)}
    {link('analysis', 'Risk analysis', Activity)}
    {link('predictions', 'Predictions', Database)}
    {link('alerts', 'Alerts', AlertTriangle)}
    <div className="side-foot"><span className="demo-label"><i /> PROTOTYPE MODE</span><p>For research and demonstration only. Not an official warning service.</p><div className="account"><b>FR</b><span>Flood research<small>Local workspace</small></span></div></div>
  </nav>;
}
