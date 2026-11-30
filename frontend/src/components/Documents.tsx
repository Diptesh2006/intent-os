import { useState } from 'react';

const LABELS: Record<string, string> = {
  complaint: 'Complaint',
  reopening: 'Reopening request',
  escalation: 'Escalation',
};

export function Documents({ documents }: { documents: Record<string, string> }) {
  const keys = Object.keys(documents).sort((a, b) => Object.keys(LABELS).indexOf(b) - Object.keys(LABELS).indexOf(a));
  const [active, setActive] = useState(keys[0]);
  const current = active && documents[active] ? active : keys[0];
  const [copied, setCopied] = useState(false);
  if (!current) return null;
  return (
    <div className="documents">
      <div className="tabs" role="tablist">
        {keys.map((k) => (
          <button key={k} role="tab" aria-selected={k === current} className={k === current ? 'active' : ''} onClick={() => setActive(k)} type="button">
            {LABELS[k] ?? k}
          </button>
        ))}
        <button
          className="ghost small copy"
          type="button"
          onClick={() => {
            navigator.clipboard?.writeText(documents[current]).then(() => {
              setCopied(true);
              setTimeout(() => setCopied(false), 1500);
            });
          }}
        >
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="letter">{documents[current]}</pre>
    </div>
  );
}
