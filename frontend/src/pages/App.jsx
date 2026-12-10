import Dashboard from './Dashboard.jsx';
import { useCallback, useEffect, useState } from 'react';

const PAGE_PATHS = {
  home: '/', dashboard: '/dashboard', prediction: '/prediction', weather: '/weather',
  map: '/map', alerts: '/alerts', history: '/history', about: '/about',
};

function pageFromPath(pathname) {
  const found = Object.entries(PAGE_PATHS).find(([, path]) => path === pathname.replace(/\/$/, '') || (path === '/' && pathname === '/'));
  return found?.[0] || 'dashboard';
}

export default function App() {
  const [activePage, setActivePage] = useState(() => pageFromPath(window.location.pathname));
  const navigate = useCallback((page) => {
    const path = PAGE_PATHS[page] || PAGE_PATHS.dashboard;
    if (window.location.pathname !== path) window.history.pushState({ page }, '', path);
    setActivePage(page in PAGE_PATHS ? page : 'dashboard');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  useEffect(() => {
    const onPopState = () => setActivePage(pageFromPath(window.location.pathname));
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  return <Dashboard activePage={activePage} navigate={navigate} />;
}
