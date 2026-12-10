import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import ChartPanel from './ChartPanel.jsx';

export default function FloodRiskProbabilityChart({ records, loading }) {
  const data = records.map((row) => ({ date: row.createdAt, probabilityPct: row.floodProbability * 100 }));
  return <ChartPanel title="Flood-risk probability" subtitle="Saved model probability over time · percent" data={data} loading={loading} emptyMessage="No saved predictions exist for this location yet.">
    <ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
      <CartesianGrid stroke="#e9eee9" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 9 }} tickFormatter={(value) => new Date(value).toLocaleDateString()} minTickGap={22} /><YAxis domain={[0, 100]} tick={{ fontSize: 9 }} unit="%" /><Tooltip labelFormatter={(value) => new Date(value).toLocaleString()} formatter={(value) => [`${Number(value).toFixed(1)}%`, 'Flood probability']} />
      <Line type="monotone" dataKey="probabilityPct" stroke="#c08b32" strokeWidth={2} dot={{ r: 2 }} name="Flood probability" />
    </LineChart></ResponsiveContainer>
  </ChartPanel>;
}
