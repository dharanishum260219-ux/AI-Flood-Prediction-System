import { Activity, ShieldAlert } from 'lucide-react';
import FloodPrediction from '../components/FloodPrediction.jsx';

export default function PredictionPage({ location, weather, rainfall, modelReady, dataVersion, onPrediction }) {
  return <div className="hg-page-stack">
    <section className="hg-page-heading"><div><span className="hg-eyebrow"><Activity size={14} /> MODEL INFERENCE</span><h2>Flood Prediction</h2><p>Review model inputs and submit a validated feature vector to FastAPI.</p></div><span className={`hg-data-kind ${modelReady ? 'good' : 'bad'}`}>{modelReady ? 'XGBOOST READY' : 'MODEL UNAVAILABLE'}</span></section>
    <div className="hg-prototype-note"><ShieldAlert size={16} /><span>Model estimates reproduce provisional dataset labels. Do not treat probability as guaranteed confidence or emergency guidance.</span></div>
    <FloodPrediction key={location?.locationId || 'no-location'} location={location} weather={weather} rainfall={rainfall} modelReady={modelReady} dataVersion={dataVersion} onPrediction={onPrediction} />
  </div>;
}
