import { useRef, useState } from 'react';
import { Minus, Plus, RotateCcw } from 'lucide-react';
import './map.css';

const sites = [
  { id: 'upper', name: 'Upper gauge', x: 265, y: 111, note: 'Upstream monitoring point' },
  { id: 'lower', name: 'Lowland gauge', x: 505, y: 207, note: 'Downstream monitoring point' },
];

export default function CatchmentSketch({ values, result }) {
  const [layers, setLayers] = useState({ rainfall: true, river: true, risk: true });
  const [selected, setSelected] = useState('upper');
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const drag = useRef(null);
  const activeSite = sites.find(site => site.id === selected) || sites[0];
  const riskColor = {
    'Low Risk': '#76a58a',
    'Moderate Risk': '#d1a449',
    'High Risk': '#dc8550',
    'Severe Risk': '#c65d45',
  }[result?.category] || '#76a58a';
  const rainRadius = Math.min(68, 22 + (values.rainfall_24h_mm / 1000) * 46);
  const riverHeight = Math.min(10, Math.max(2, 5 + values.river_level_change_m * 2));

  function moveMap(event) {
    if (!drag.current) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const factor = 720 / rect.width;
    setPan({ x: drag.current.x + (event.clientX - drag.current.pointerX) * factor, y: drag.current.y + (event.clientY - drag.current.pointerY) * factor });
  }

  return <div className="interactive-map">
    <div className="map-toolbar" aria-label="Map layers and zoom controls">
      <div className="map-layers">{[['rainfall','Rainfall'],['river','River'],['risk','Risk overlay']].map(([key,label])=><label key={key}><input type="checkbox" checked={layers[key]} onChange={e=>setLayers({...layers,[key]:e.target.checked})}/>{label}</label>)}</div>
      <div className="map-zoom"><button type="button" aria-label="Zoom in" onClick={()=>setZoom(z=>Math.min(2.2,z+.2))}><Plus size={13}/></button><button type="button" aria-label="Zoom out" onClick={()=>setZoom(z=>Math.max(.8,z-.2))}><Minus size={13}/></button><button type="button" aria-label="Reset map view" onClick={()=>{setZoom(1);setPan({x:0,y:0});}}><RotateCcw size={12}/></button></div>
    </div>
    <svg className="catchment-map" viewBox="0 0 720 300" role="img" aria-label="Interactive illustrative catchment map. Drag to pan; use controls to zoom and toggle layers." onPointerDown={e=>{drag.current={pointerX:e.clientX,pointerY:e.clientY,x:pan.x,y:pan.y};e.currentTarget.setPointerCapture(e.pointerId);}} onPointerMove={moveMap} onPointerUp={()=>{drag.current=null;}} onPointerCancel={()=>{drag.current=null;}}>
      <g transform={`translate(${360*(1-zoom)+pan.x} ${150*(1-zoom)+pan.y}) scale(${zoom})`}>
        <path className="map-land" d="M0 0h720v300H0z"/><path className="map-hill" d="M0 45 88 18l92 39 84-35 76 45 98-50 90 45 102-31 90 36v70l-98 28-78-32-93 44-85-38-84 48-91-34-88 25-103-43z"/>
        <path className="map-contour" d="M-20 68C80 15 130 86 224 56S370 30 433 71 574 94 740 35M-10 108C93 48 144 119 236 85S361 64 437 99 582 131 736 67M-12 148C89 87 152 155 248 121S368 98 451 134 592 164 742 102M-10 184C92 128 168 190 264 157S390 136 466 166 600 200 742 139"/>
        {layers.risk&&<path d="M382 128c27-21 57-14 75-2 22 14 46 11 67 31 15 14 8 41-12 53-31 17-61 14-88 2-28-13-64-4-79-29-11-19 12-42 37-55z" fill={riskColor} opacity=".22" stroke={riskColor} strokeWidth="2" strokeDasharray="6 5"/>}
        {layers.rainfall&&<><circle cx="265" cy="111" r={rainRadius} fill="#6ba9c0" opacity=".14"/><circle cx="265" cy="111" r={rainRadius} fill="none" stroke="#5d9eb5" strokeWidth="2" strokeDasharray="5 5"/><circle cx="505" cy="207" r={rainRadius*.72} fill="#6ba9c0" opacity=".12"/></>}
        {layers.river&&<><path className="map-river" strokeWidth={riverHeight} d="M-10 232C78 202 111 164 193 188S295 242 368 198 459 151 517 181 618 223 738 157M156 5C177 61 230 89 227 133S208 180 193 188M520 0C481 50 493 95 467 138S436 170 428 207"/><path d="M210 182l12 7-13 5M493 174l12 7-13 5" fill="none" stroke="#fff" strokeWidth="2"/></>}
        {sites.map(site=><g key={site.id} className="map-marker" role="button" tabIndex="0" aria-label={`Select ${site.name}`} onClick={()=>setSelected(site.id)} onKeyDown={e=>e.key==='Enter'&&setSelected(site.id)}>
          <circle cx={site.x} cy={site.y} r="12" fill={selected===site.id?'#1c5548':'#fff'} stroke="#fff" strokeWidth="3"/><circle cx={site.x} cy={site.y} r="4" fill={selected===site.id?'#fff':'#1c5548'}/><text x={site.x+17} y={site.y+4}>{site.name.toUpperCase()}</text>
        </g>)}
        <text className="map-area" x="78" y="65">UPPER CATCHMENT</text><text className="map-area" x="530" y="108">LOW-LYING AREA</text>
      </g>
    </svg>
    <div className="map-summary"><div><b>{activeSite.name}</b><span>{activeSite.note}</span></div><div className="map-readings"><span>Rain <b>{values.rainfall_24h_mm.toFixed(1)} mm</b></span><span>River <b>{values.river_level_m.toFixed(2)} m</b></span><span>Change <b>{values.river_level_change_m>=0?'+':''}{values.river_level_change_m.toFixed(2)} m</b></span><span>Risk <b style={{color:riskColor}}>{result?.category || 'Not calculated'}</b></span></div></div>
    <div className="map-caption">Illustrative catchment · no geographic coordinates or live sensor feed</div>
  </div>;
}
