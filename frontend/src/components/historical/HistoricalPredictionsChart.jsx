import { useMemo } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import ChartPanel from './ChartPanel.jsx';

export default function HistoricalPredictionsChart({ records, loading }) {
  const data = useMemo(() => {
    const daily = new Map();
    for (const record of records) {
      const date = new Date(record.createdAt).toLocaleDateString();
      const row = daily.get(date) || { date, floodClass: 0, noFloodClass: 0 };
      if (record.predictedOutcome === 1) row.floodClass += 1;
      else row.noFloodClass += 1;
      daily.set(date, row);
    }
    return [...daily.values()];
  }, [records]);
  return <ChartPanel title="Historical flood predictions" subtitle="Saved model classes by prediction date · count" data={data} loading={loading} emptyMessage="No historical model predictions are stored for this location yet.">
    <ResponsiveContainer width="100%" height="100%"><BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
      <CartesianGrid stroke="#e9eee9" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 9 }} minTickGap={22} /><YAxis allowDecimals={false} tick={{ fontSize: 9 }} /><Tooltip /><Legend wrapperStyle={{ fontSize: 9 }} />
      <Bar dataKey="noFloodClass" name="Predicted no flood" fill="#75a78a" radius={[3, 3, 0, 0]} /><Bar dataKey="floodClass" name="Predicted flood" fill="#c96b58" radius={[3, 3, 0, 0]} />
    </BarChart></ResponsiveContainer>
  </ChartPanel>;
}
