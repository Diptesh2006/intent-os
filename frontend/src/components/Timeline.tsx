import { Link } from 'react-router-dom';
import type { TimelineEvent } from '../api/client';
import { dateTime, relativeTime } from '../lib/format';
import { eventLabel } from '../lib/states';

const SOURCE_LABEL: Record<string, string> = {
  user: 'You',
  'demo-authority': 'Authority',
  authority: 'Authority',
  proofloop: 'ProofLoop',
  'verification-engine': 'Proof engine',
  system: 'System',
};

function detail(e: TimelineEvent): string | null {
  const p = e.payload ?? {};
  if (e.event_type === 'PROOF_CHECK_COMPLETED') return `${p.verdict} · ${p.reason ?? ''}`;
  return (p.reason ?? p.note ?? (p.reference ? `Reference ${p.reference}` : null)) as string | null;
}

function tone(e: TimelineEvent): string {
  if (e.event_type === 'PROOF_CHECK_COMPLETED') return e.payload?.verdict === 'VERIFIED' ? 'success' : 'danger';
  if (['VERIFICATION_FAILED', 'SLA_BREACHED'].includes(e.event_type)) return 'danger';
  if (e.event_type === 'OUTCOME_VERIFIED') return 'success';
  if (e.event_type.startsWith('AUTHORITY_MARKED')) return 'warn';
  return 'neutral';
}

export interface FeedItem extends TimelineEvent {
  intentId?: string;
  intentTitle?: string;
}

export function Timeline({ events, now, limit }: { events: FeedItem[]; now: Date; limit?: number }) {
  const items = limit ? events.slice(0, limit) : events;
  return (
    <ol className="timeline">
      {items.map((e, i) => (
        <li key={`${e.created_at}-${e.event_type}-${i}`} className={`event tone-${tone(e)}`}>
          <span className="event-dot" />
          <div className="event-body">
            <div className="event-head">
              <strong>{eventLabel(e.event_type)}</strong>
              <time dateTime={e.created_at} title={dateTime(e.created_at)}>{relativeTime(e.created_at, now)}</time>
            </div>
            {detail(e) && <p>{detail(e)}</p>}
            <small className="event-meta">
              {SOURCE_LABEL[e.source] ?? e.source}
              {e.intentId && (
                <>
                  {' · '}
                  <Link to={`/intents/${e.intentId}`}>{e.intentTitle}</Link>
                </>
              )}
            </small>
          </div>
        </li>
      ))}
    </ol>
  );
}
