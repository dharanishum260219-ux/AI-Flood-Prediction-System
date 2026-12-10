import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import ChartPanel from './ChartPanel.jsx';

export default function RainfallTrendChart({ records, loading }) {
  const data = records.map((row) => ({ date: row.date, rainMm: row.rainMm }));
  return <ChartPanel title="Rainfall trends" subtitle="Historical daily rain totals from SQLite · mm" data={data} loading={loading} emptyMessage="No historical rainfall has been stored for this location yet.">
    <ResponsiveContainer width="100%" height="100%"><AreaChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
      <CartesianGrid stroke="#e9eee9" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 9 }} tickFormatter={(value) => String(value).slice(5)} minTickGap={22} /><YAxis tick={{ fontSize: 9 }} unit=" mm" /><Tooltip labelFormatter={(value) => `Date: ${value}`} formatter={(value) => [`${Number(value).toFixed(1)} mm`, 'Rainfall']} />
      <Area type="monotone" dataKey="rainMm" stroke="#4d9280" fill="#b9d8cc" connectNulls={false} name="Rainfall" />
    </AreaChart></ResponsiveContainer>
  </ChartPanel>;
}
