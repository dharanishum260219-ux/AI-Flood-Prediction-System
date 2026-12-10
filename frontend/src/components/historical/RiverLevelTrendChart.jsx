import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import ChartPanel from './ChartPanel.jsx';

export default function RiverLevelTrendChart({ records, loading }) {
  const data = records.map((row) => ({ date: row.observedAt, waterLevelM: row.waterLevelM }));
  return <ChartPanel title="River water-level trends" subtitle="Measured available gauge readings only · m" data={data} loading={loading} emptyMessage="No measured water-level history is available. Discharge values are not substituted for water level.">
    <ResponsiveContainer width="100%" height="100%"><LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
      <CartesianGrid stroke="#e9eee9" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 9 }} tickFormatter={(value) => new Date(value).toLocaleDateString()} minTickGap={22} /><YAxis tick={{ fontSize: 9 }} unit=" m" /><Tooltip labelFormatter={(value) => new Date(value).toLocaleString()} formatter={(value) => [`${Number(value).toFixed(2)} m`, 'Water level']} />
      <Line type="monotone" dataKey="waterLevelM" stroke="#4e839a" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} name="Water level" />
    </LineChart></ResponsiveContainer>
  </ChartPanel>;
}
