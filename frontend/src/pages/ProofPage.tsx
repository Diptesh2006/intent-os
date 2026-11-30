import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import type { Intent, TimelineEvent } from '../api/client';
import { CompareSlider, comparePair } from '../components/Evidence';
import { ErrorNote, Spinner } from '../components/ui';
import { useIntent } from '../hooks/data';
import { shortDate } from '../lib/format';
import { CATEGORY_ICON } from '../lib/states';

interface Milestone {
  date: string;
  label: string;
  tone: 'neutral' | 'warn' | 'danger' | 'success';
}

const MILESTONES: Record<string, (e: TimelineEvent) => Omit<Milestone, 'date'> | null> = {
  INTENT_CREATED: () => ({ label: 'Reported', tone: 'neutral' }),
  COMPLAINT_SUBMITTED: () => ({ label: 'Complaint filed', tone: 'neutral' }),
  AUTHORITY_MARKED_RESOLVED: () => ({ label: 'Marked “resolved”', tone: 'warn' }),
  AUTHORITY_MARKED_REPAIRED: () => ({ label: 'Marked repaired', tone: 'warn' }),
  PROOF_CHECK_COMPLETED: (e) =>
    e.payload?.verdict === 'VERIFIED'
      ? { label: 'Proof: fixed', tone: 'success' }
      : e.payload?.verdict === 'UNVERIFIED'
        ? { label: 'Proof: not fixed', tone: 'danger' }
        : null,
  SLA_BREACHED: () => ({ label: 'Deadline missed · escalated', tone: 'danger' }),
  REOPEN_ACCEPTED: () => ({ label: 'Reopened', tone: 'warn' }),
  OUTCOME_VERIFIED: () => ({ label: 'Verified fixed', tone: 'success' }),
};

export function milestones(intent: Intent): Milestone[] {
  return [...(intent.timeline ?? [])]
    .reverse()
    .flatMap((e) => {
      const m = MILESTONES[e.event_type]?.(e);
      return m ? [{ ...m, date: e.created_at }] : [];
    });
}

export function ProofPage() {
  const { id } = useParams();
  const { data: intent, isLoading, error } = useIntent(id);
  const [copied, setCopied] = useState(false);
  if (isLoading) return <div className="proof-page"><Spinner /></div>;
  if (error || !intent) return <div className="proof-page"><ErrorNote error={error ?? 'Not found'} /></div>;

  const verified = intent.state === 'VERIFIED_COMPLETE';
  const caught = (intent.timeline ?? []).some((e) => e.event_type === 'PROOF_CHECK_COMPLETED' && e.payload?.verdict === 'UNVERIFIED');
  const pair = comparePair(intent);
  const days = Math.round((new Date(intent.updated_at).getTime() - new Date(intent.created_at).getTime()) / 86_400_000);
  const when = days < 1 ? 'the same day it was reported' : `${days} day${days === 1 ? '' : 's'} after the report`;

  return (
    <div className="proof-page">
      <article className="proof-card">
        <header>
          <span className="brand-mark">◎</span> ProofLoop proof card
          <span className={`proof-stamp ${verified ? 'ok' : 'open'}`}>{verified ? 'VERIFIED' : 'IN PROGRESS'}</span>
        </header>
        <h1>
          {CATEGORY_ICON[intent.structured_intent.category ?? 'other']} {intent.title}
        </h1>
        <p className="muted">
          {intent.structured_intent.location?.landmark} · {intent.structured_intent.department}
          {intent.complaint_reference && <> · Ref {intent.complaint_reference}</>}
        </p>
        {caught && (
          <p className="proof-headline">
            The authority said it was resolved. <strong>The evidence said otherwise.</strong> ProofLoop reopened it
            {verified ? ` and followed through until it was actually fixed, ${when}.` : ' and is still following up.'}
          </p>
        )}
        <ol className="milestones">
          {milestones(intent).map((m, i) => (
            <li key={i} className={`tone-${m.tone}`}>
              <time>{shortDate(m.date)}</time>
              <span>{m.label}</span>
            </li>
          ))}
        </ol>
        {pair && <CompareSlider before={pair[0]} after={pair[1]} labels={['Reported', verified ? 'Verified' : 'Latest']} />}
        <footer>
          <button
            className="ghost small"
            type="button"
            onClick={() => navigator.clipboard?.writeText(window.location.href).then(() => setCopied(true))}
          >
            {copied ? 'Link copied' : 'Copy link'}
          </button>
          <Link to={`/intents/${intent.id}`} className="ghost small">Open case →</Link>
        </footer>
      </article>
    </div>
  );
}
