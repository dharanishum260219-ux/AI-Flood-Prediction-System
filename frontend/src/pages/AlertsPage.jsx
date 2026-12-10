import { BellRing } from 'lucide-react';
import AlertPanel from '../components/AlertPanel.jsx';

export default function AlertsPage({ alerts, loading, error }) {
  return <div className="hg-page-stack">
    <section className="hg-page-heading"><div><span className="hg-eyebrow"><BellRing size={14} /> DASHBOARD NOTICES</span><h2>Early Warning & Alerts</h2><p>Notices created by the prediction workflow and stored by the backend.</p></div><span className="hg-data-kind">{alerts.length} STORED</span></section>
    <div className="hg-prototype-note"><BellRing size={16} /><span>These are dashboard-only model notices, not official bulletins. Email, SMS, push notifications, or emergency dispatch are not configured.</span></div>
    <AlertPanel alerts={alerts} loading={loading} error={error} />
  </div>;
}
