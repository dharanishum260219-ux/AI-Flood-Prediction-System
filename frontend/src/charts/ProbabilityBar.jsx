const categories = [
  { label: 'Low Risk', range: '<25%', color: '#76a58a' },
  { label: 'Moderate Risk', range: '25% to <50%', color: '#d1a449' },
  { label: 'High Risk', range: '50% to <75%', color: '#dc8550' },
  { label: 'Severe Risk', range: '75%-100%', color: '#c65d45' },
];

export default function ProbabilityBar({ value = 0, category }) {
  const boundedValue = Math.min(100, Math.max(0, Number(value) || 0));
  const selected = categories.find(item => item.label === category);
  return <>
    <div className="prob-track" aria-label={`Predicted probability ${boundedValue}%`}><i style={{ width: `${boundedValue}%`, backgroundColor: selected?.color || '#839c72' }}/></div>
    <div className="risk-category-legend" aria-label="Risk category probability ranges">
      {categories.map(item => <span key={item.label} className={item.label === category ? 'active' : ''}>
        <i style={{ backgroundColor: item.color }}/><b>{item.label}</b><small>{item.range}</small>
      </span>)}
    </div>
  </>;
}
