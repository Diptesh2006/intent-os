import type { ReactNode } from 'react';
import type { State } from '../api/client';
import { STATE_INFO } from '../lib/states';

export function StateBadge({ state }: { state: State }) {
  const info = STATE_INFO[state];
  return <span className={`badge tone-${info.tone}`}>{info.label}</span>;
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return <small className="eyebrow">{children}</small>;
}

export function Section({ title, eyebrow, action, children, className = '' }: {
  title: string;
  eyebrow?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`section ${className}`}>
      <div className="section-head">
        <div>
          {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
          <h3>{title}</h3>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div className="spinner" role="status">
      <span className="spinner-dot" />
      {label}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  return <p className="error-note" role="alert">{error instanceof Error ? error.message : String(error)}</p>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
