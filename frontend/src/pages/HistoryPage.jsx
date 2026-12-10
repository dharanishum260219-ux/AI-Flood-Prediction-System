import { Suspense } from 'react';
import { Database } from 'lucide-react';
import PredictionHistory from '../components/PredictionHistory.jsx';

export default function HistoryPage({ predictions, loading, chartHistory, chartLoading, chartError, RainfallTrendChart, RiverLevelTrendChart, FloodRiskProbabilityChart, HistoricalPredictionsChart, PredictionComparisonChart }) {
  return <div className="hg-page-stack">
    <section className="hg-page-heading"><div><span className="hg-eyebrow"><Database size={14} /> SQLITE HISTORY</span><h2>Prediction History & Analytics</h2><p>Saved model results and historical series returned by the backend.</p></div><span className="hg-data-kind">{predictions.length} RECENT RECORDS</span></section>
    <div className="hg-prototype-note"><Database size={16} /><span>Model performance and historical measurements are shown only when supported by saved backend data. No static example metrics are used.</span></div>
    <PredictionHistory predictions={predictions} loading={loading} />
    {chartError && <div className="stitch-state-banner error" role="status">Historical chart data could not be loaded: {chartError}</div>}
    <Suspense fallback={<div className="stitch-loading-card">Loading historical analytics…</div>}><div className="hg-analytics-grid">
      <RainfallTrendChart records={chartHistory?.rainfall || []} loading={chartLoading} />
      <RiverLevelTrendChart records={chartHistory?.riverLevels || []} loading={chartLoading} />
      <FloodRiskProbabilityChart records={chartHistory?.predictions || []} loading={chartLoading} />
      <HistoricalPredictionsChart records={chartHistory?.predictions || []} loading={chartLoading} />
      <PredictionComparisonChart records={chartHistory?.predictions || []} loading={chartLoading} />
    </div></Suspense>
  </div>;
}
