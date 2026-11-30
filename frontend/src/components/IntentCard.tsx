import { Link } from 'react-router-dom';
import type { Intent } from '../api/client';
import { CATEGORY_ICON, STATE_INFO, progress, reopenCount } from '../lib/states';
import { relativeTime } from '../lib/format';
import { StateBadge } from './ui';

export function IntentCard({ intent, now }: { intent: Intent; now: Date }) {
  const info = STATE_INFO[intent.state];
  const reopened = reopenCount(intent);
  const check = intent.proof_checks?.[0];
  return (
    <Link to={`/intents/${intent.id}`} className={`intent-card ${info.needsYou ? 'needs-you' : ''}`}>
      <div className="intent-card-top">
        <StateBadge state={intent.state} />
        <span className="cat-icon" aria-hidden>{CATEGORY_ICON[intent.structured_intent.category ?? 'other']}</span>
      </div>
      <h4>{intent.title}</h4>
      <p className="muted">
        {intent.structured_intent.location?.landmark ?? 'Location pending'} · {relativeTime(intent.created_at, now)}
      </p>
      <div className="bar" aria-label={`${progress(intent)}% complete`}>
        <i style={{ width: `${progress(intent)}%` }} className={`tone-${info.tone}`} />
      </div>
      <div className="intent-card-foot">
        <span>{info.needsYou ? '● ' : ''}{info.next}</span>
        <span className="chips">
          {check && <span className={`chip verdict-${check.verdict.toLowerCase()}`}>Proof: {check.verdict.toLowerCase()}</span>}
          {reopened > 0 && <span className="chip">Reopened ×{reopened}</span>}
          {intent.escalated && <span className="chip danger">Escalated</span>}
        </span>
      </div>
    </Link>
  );
}
