import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import ChartPanel from './ChartPanel.jsx';

export default function PredictionComparisonChart({ records, loading }) {
  const data = records.filter((row) => row.actualOutcome === 0 || row.actualOutcome === 1).map((row) => ({
    date: new Date(row.createdAt).toLocaleDateString(),
    predictionId: row.predictionId,
    predictedOutcome: row.predictedOutcome,
    actualOutcome: row.actualOutcome,
  }));
  return <ChartPanel title="Predicted vs actual outcomes" subtitle="Only rows with a recorded actual outcome are compared." data={data} loading={loading} emptyMessage="Actual outcomes have not been recorded for saved predictions. This comparison will appear when verified outcomes are available.">
    <ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
      <CartesianGrid stroke="#e9eee9" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 9 }} minTickGap={22} /><YAxis domain={[0, 1]} ticks={[0, 1]} tickFormatter={(value) => value === 1 ? 'Flood' : 'No flood'} tick={{ fontSize: 8 }} /><Tooltip formatter={(value, name) => [Number(value) === 1 ? 'Flood' : 'No flood', name]} /><Legend wrapperStyle={{ fontSize: 9 }} />
      <Bar dataKey="predictedOutcome" name="Predicted outcome" fill="#6587a3" radius={[3, 3, 0, 0]} /><Bar dataKey="actualOutcome" name="Recorded actual outcome" fill="#d1a448" radius={[3, 3, 0, 0]} />
    </BarChart></ResponsiveContainer>
  </ChartPanel>;
}
