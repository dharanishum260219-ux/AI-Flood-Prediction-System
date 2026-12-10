import { Suspense } from 'react';
import { MapPin } from 'lucide-react';

export default function MapPage({ FloodMap, locations, selectedId, onSelect, predictions, riverReadings, mapStyle, onMapStyleChange }) {
  return <div className="hg-page-stack">
    <section className="hg-page-heading"><div><span className="hg-eyebrow"><MapPin size={14} /> LOCATION EXPLORER</span><h2>Flood Risk Map</h2><p>Choose a station marker to inspect location metadata and saved model results.</p></div><span className="hg-data-kind">{locations.length} CONFIGURED STATIONS</span></section>
    <div className="hg-prototype-note"><MapPin size={16} /><span>Map markers show saved model predictions only. No observed flood boundaries or live river levels are inferred from location data.</span></div>
    <Suspense fallback={<div className="stitch-loading-card">Loading interactive map…</div>}><FloodMap locations={locations} selectedId={selectedId} onSelect={onSelect} predictions={predictions} riverReadings={riverReadings} tileStyle={mapStyle} onTileStyleChange={onMapStyleChange} /></Suspense>
  </div>;
}
