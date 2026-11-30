import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { useLiveUpdates, useStatus } from '../hooks/data';
import { initials } from '../lib/format';
import { CaptureModal } from './CaptureModal';
import { DirectorPanel } from './DirectorPanel';

const CaptureContext = createContext<() => void>(() => undefined);
export const useOpenCapture = () => useContext(CaptureContext);

export function Layout() {
  const { data: status } = useStatus();
  const connected = useLiveUpdates();
  const [capture, setCapture] = useState(false);
  const [director, setDirector] = useState(false);
  const openCapture = useCallback(() => setCapture(true), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.matches?.('input, textarea');
      if (e.shiftKey && e.key.toLowerCase() === 'd' && !typing && status?.demo_mode) setDirector((d) => !d);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [status?.demo_mode]);

  return (
    <CaptureContext.Provider value={openCapture}>
      <div className="shell">
        <aside className="sidebar">
          <NavLink to="/" className="brand">
            <span className="brand-mark">◎</span>
            <span>
              IntentOS
              <small>ProofLoop</small>
            </span>
          </NavLink>
          <nav>
            <NavLink to="/" end>⌂ <span>Overview</span></NavLink>
            <NavLink to="/map">◉ <span>Map</span></NavLink>
            <NavLink to="/evidence">▣ <span>Evidence vault</span></NavLink>
          </nav>
          <button className="primary speak-btn" onClick={openCapture} type="button">● <span>New intention</span></button>
          <footer>
            <div className="provider">
              <span className={`dot ${status?.configured ? 'on' : ''}`} />
              {status?.configured ? `Live AI · ${status.model}` : 'Offline AI engines'}
            </div>
            <div className="provider">
              <span className={`dot ${connected ? 'on' : 'off'}`} />
              {connected ? 'Live updates' : 'Reconnecting…'}
            </div>
            {status?.demo_mode && (
              <button className="ghost small" onClick={() => setDirector((d) => !d)} type="button">🎬 Director</button>
            )}
            <div className="me">
              <b>{initials(status?.profile_name ?? '')}</b>
              <span>{status?.profile_name}<small>{status?.city}</small></span>
            </div>
          </footer>
        </aside>
        <main className="main">
          <Outlet />
        </main>
      </div>
      {capture && <CaptureModal onClose={() => setCapture(false)} />}
      <DirectorPanel open={director} onClose={() => setDirector(false)} />
    </CaptureContext.Provider>
  );
}
