import { useEffect, useMemo, useState } from 'react';
import { MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const riskNames = ['Low Risk', 'Medium Risk', 'High Risk'];
const riskStyles = ['risk-low', 'risk-medium', 'risk-high'];

function markerIcon(riskLevel, selected) {
  const category = Number.isInteger(riskLevel) && riskLevel >= 0 && riskLevel <= 2 ? riskStyles[riskLevel] : 'risk-unknown';
  return L.divIcon({
    className: `flood-map-marker ${category}${selected ? ' marker-selected' : ''}`,
    html: '<span></span>', iconSize: [24, 24], iconAnchor: [12, 12], popupAnchor: [0, -11],
  });
}

function Recenter({ center }) {
  const map = useMap();
  useEffect(() => { map.setView(center, map.getZoom()); }, [center[0], center[1], map]);
  return null;
}

function distanceKm(from, to) {
  const radians = (degrees) => degrees * Math.PI / 180;
  const dLat = radians(to.latitude - from.latitude);
  const dLon = radians(to.longitude - from.longitude);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(radians(from.latitude)) * Math.cos(radians(to.latitude)) * Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function latestPredictionFor(location, predictions) {
  return predictions.find((prediction) => {
    if (prediction.location && prediction.location.toLocaleLowerCase() === location.name.toLocaleLowerCase()) return true;
    return prediction.latitude != null && prediction.longitude != null
      && Math.abs(prediction.latitude - location.latitude) < 0.001
      && Math.abs(prediction.longitude - location.longitude) < 0.001;
  }) || null;
}

function riskLabel(prediction) {
  if (!prediction || !Number.isInteger(prediction.floodRiskLevel)) return 'No saved prediction';
  return riskNames[prediction.floodRiskLevel] || 'Risk unavailable';
}

function riskBadgeClass(prediction) {
  return Number.isInteger(prediction?.floodRiskLevel) ? riskStyles[prediction.floodRiskLevel] : 'risk-unknown';
}

function riverDetails(location, readings) {
  const reading = readings.find((row) => row.location === location.name
    || (row.dhmStation && location.dhmStation && row.dhmStation === location.dhmStation));
  if (!reading) return 'Gauge reading unavailable';
  if (!reading.available || reading.waterLevelM == null || reading.provenance?.isSimulated) return 'Gauge reading unavailable';
  return `Gauge ${Number(reading.waterLevelM).toFixed(2)} m · observed ${new Date(reading.observedAt).toLocaleString()}`;
}

const TILE_STYLES = {
  street: { label: 'Street', url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' },
  satellite: { label: 'Satellite', url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', attribution: 'Tiles &copy; Esri' },
  dark: { label: 'Dark', url: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', attribution: '&copy; OpenStreetMap &copy; CARTO' },
};

export default function FloodMap({ locations = [], selectedId, onSelect, predictions = [], riverReadings = [], tileStyle = 'street', onTileStyleChange = () => {} }) {
  const [search, setSearch] = useState('');
  const searchable = useMemo(() => locations.filter((item) => Number.isFinite(item.latitude) && Number.isFinite(item.longitude)), [locations]);
  const matches = useMemo(() => {
    const term = search.trim().toLocaleLowerCase();
    if (!term) return searchable;
    return searchable.filter((item) => `${item.name} ${item.river || ''} ${item.basin || ''} ${item.dhmStation || ''}`.toLocaleLowerCase().includes(term));
  }, [searchable, search]);
  const selected = searchable.find((item) => item.locationId === selectedId) || null;
  const mapFocus = matches.find((item) => item.locationId === selectedId) || matches[0] || selected || null;
  const center = mapFocus ? [mapFocus.latitude, mapFocus.longitude] : [28.2, 84.0];
  const selectedPrediction = selected ? latestPredictionFor(selected, predictions) : null;
  const nearby = useMemo(() => {
    if (!mapFocus) return [];
    return matches.map((item) => ({ ...item, distance: distanceKm(mapFocus, item) }))
      .sort((a, b) => a.distance - b.distance).slice(0, 5);
  }, [matches, mapFocus?.locationId]);

  return <article className="panel flood-map-panel" id="map">
    <div className="data-panel-title">
      <div className="data-panel-icon">⌖</div>
      <div><h3>Flood risk by monitoring station</h3><p>Markers show station locations and saved model results. No observed flood boundaries are drawn.</p></div>
      <span className="source-tag">{matches.length} LOCATIONS</span>
    </div>

    <label className="location-search map-search"><span aria-hidden="true">⌕</span><input aria-label="Search locations on map" placeholder="Search by location, river, basin, or station ID" value={search} onChange={(event) => setSearch(event.target.value)} /></label>

    {selected && <div className="map-risk-summary">
      <div><span>SELECTED LOCATION</span><b>{selected.name}</b><small>{selected.river || 'River unavailable'} · {selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)}</small></div>
      <div className={`map-risk-value ${riskBadgeClass(selectedPrediction)}`}>
        <span>LAST SAVED MODEL RESULT</span>
        <b>{riskLabel(selectedPrediction)}</b>
        {selectedPrediction ? <small>{(selectedPrediction.floodProbability * 100).toFixed(1)}% flood probability · {new Date(selectedPrediction.createdAt).toLocaleString()}</small> : <small>No prediction has been saved for this location.</small>}
      </div>
    </div>}

    <div className="map-frame">
      <MapContainer center={center} zoom={mapFocus ? 7 : 6} scrollWheelZoom className="flood-map">
        <Recenter center={center} />
        <TileLayer key={tileStyle} attribution={TILE_STYLES[tileStyle]?.attribution || TILE_STYLES.street.attribution} url={TILE_STYLES[tileStyle]?.url || TILE_STYLES.street.url} />
        {matches.map((location) => {
          const prediction = latestPredictionFor(location, predictions);
          return <Marker key={location.locationId} position={[location.latitude, location.longitude]} icon={markerIcon(prediction?.floodRiskLevel, location.locationId === selectedId)} eventHandlers={{ click: () => onSelect(location.locationId) }}>
            <Popup>
              <b>{location.name}</b><br />
              {location.river || 'River unavailable'}{location.basin ? ` · ${location.basin}` : ''}<br />
              {location.latitude.toFixed(5)}, {location.longitude.toFixed(5)}<br />
              <b>Model result:</b> {riskLabel(prediction)}<br />
              {prediction ? `Flood probability ${(prediction.floodProbability * 100).toFixed(1)}% · ${new Date(prediction.createdAt).toLocaleString()}` : 'No saved prediction'}<br />
              <b>River:</b> {riverDetails(location, riverReadings)}<br />
              <button type="button" className="map-select-button" onClick={() => onSelect(location.locationId)}>Select this location</button>
            </Popup>
          </Marker>;
        })}
      </MapContainer>
      <div className="map-layer-switch" role="group" aria-label="Map style">
        {Object.entries(TILE_STYLES).map(([key, style]) => <button type="button" key={key} className={tileStyle === key ? 'active' : ''} aria-pressed={tileStyle === key} onClick={() => onTileStyleChange(key)}>{style.label}</button>)}
      </div>
    </div>

    <div className="map-legend" aria-label="Map risk legend">
      <span><i className="risk-low" />Low risk</span><span><i className="risk-medium" />Medium risk</span><span><i className="risk-high" />High risk</span><span><i className="risk-unknown" />No saved prediction</span>
    </div>

    <div className="nearby-river-list">
      <h4>Nearby river stations <small>location data only; live gauge readings are shown only when available</small></h4>
      {nearby.length ? <div className="nearby-river-grid">{nearby.map((item) => {
        const prediction = latestPredictionFor(item, predictions);
        return <button type="button" key={item.locationId} className={`nearby-river-item ${item.locationId === selectedId ? 'selected' : ''}`} onClick={() => onSelect(item.locationId)}>
          <i className={riskBadgeClass(prediction)} />
          <span><b>{item.name}</b><small>{item.river || 'River unavailable'} · {item.distance.toFixed(1)} km</small></span>
          <em>{riskLabel(prediction)}</em>
        </button>;
      })}</div> : <p className="empty-state">No locations match this search.</p>}
    </div>
  </article>;
}
