import { CloudRain, MapPin } from 'lucide-react';
import RainfallTimeline from '../components/RainfallTimeline.jsx';
import WeatherCard from '../components/WeatherCard.jsx';
import RainfallCard from '../components/RainfallCard.jsx';
import RiverLevelCard from '../components/RiverLevelCard.jsx';

export default function WeatherPage({ location, weather, rainfall, riverReading, errors = {}, lastUpdatedAt }) {
  return <div className="hg-page-stack">
    <section className="hg-page-heading"><div><span className="hg-eyebrow"><CloudRain size={14} /> OBSERVATION MONITORING</span><h2>Live Weather Monitoring</h2><p>Provider observations and forecasts for the selected configured station.</p></div><span className="hg-updated-label">Last refreshed {lastUpdatedAt ? lastUpdatedAt.toLocaleString() : 'Waiting for a successful response'}</span></section>
    <section className="hg-location-banner"><MapPin size={17} /><div><small>SELECTED STATION</small><b>{location?.name || 'No station selected'}</b><span>{location ? `${location.river || 'River unavailable'} · ${location.basin || 'Basin unavailable'} · ${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)}` : 'Choose a station from the dashboard toolbar.'}</span></div><span className="hg-data-kind">{weather?.provenance?.dataType || rainfall?.provenance?.dataType || 'DATA UNAVAILABLE'}</span></section>
    <section className="hg-weather-grid"><WeatherCard weather={weather} error={errors.weather} /><RainfallCard rainfall={rainfall} error={errors.rainfall} /><RiverLevelCard reading={riverReading} error={errors.river} /></section>
    <section className="hg-page-section hg-surface"><div className="hg-section-title"><div><h3>Rainfall history and forecast</h3><p>Historical observations and forecast values remain separated and retain provider provenance.</p></div></div>
      {rainfall ? <RainfallTimeline history={rainfall.history} forecast={rainfall.forecast} /> : <p className="empty-state">{errors.rainfall || 'Rainfall data is loading.'}</p>}
    </section>
    <div className="hg-prototype-note"><CloudRain size={16} /><span>Weather and rainfall depend on external provider availability. River gauge readings remain unavailable unless a measured, authorized provider is configured; discharge is not water level.</span></div>
  </div>;
}
