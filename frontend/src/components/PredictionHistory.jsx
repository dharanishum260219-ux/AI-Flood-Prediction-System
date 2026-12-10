import { Activity } from 'lucide-react';

const riskNames = ['Low Risk', 'Medium Risk', 'High Risk'];

function Source({ value }) {
  if (!value) return <span className="source-tag source-unavailable">UNKNOWN</span>;
  const type = value.dataType || 'unavailable';
  return <span className={`source-tag source-${type}`} title={value.dataSource || ''}>
    {type.toUpperCase()}{value.isSimulated ? ' · SIMULATED' : ''}
  </span>;
}

export default function PredictionHistory({ predictions = [], loading = false }) {
  return <article className="panel" id="predictions">
    <div className="data-panel-title"><div className="data-panel-icon"><Activity size={15} /></div><div><h3>Prediction history</h3><p>Saved in the backend SQLite database.</p></div></div>
    {predictions.length ? <div className="table-wrap"><table>
      <thead><tr><th>Created</th><th>Location</th><th>Risk class</th><th>Flood probability</th><th>Data status</th></tr></thead>
      <tbody>{predictions.map((item) => <tr key={item.predictionId}>
        <td>{new Date(item.createdAt).toLocaleString()}</td><td>{item.location || 'Unavailable'}</td>
        <td>{riskNames[item.floodRiskLevel] || 'Unavailable'}</td><td>{(item.floodProbability * 100).toFixed(1)}%</td>
        <td><Source value={item.provenance} /></td>
      </tr>)}</tbody>
    </table></div> : <p className="empty-state">{loading ? 'Loading prediction history…' : 'No saved predictions yet.'}</p>}
  </article>;
}
