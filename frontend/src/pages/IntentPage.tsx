import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { Documents } from '../components/Documents';
import { CompareSlider, EvidenceGrid, VerdictCard, comparePair } from '../components/Evidence';
import { IntentMap } from '../components/MapView';
import { NextStep } from '../components/NextStep';
import { Stepper } from '../components/Stepper';
import { Timeline } from '../components/Timeline';
import { Empty, ErrorNote, Eyebrow, Section, Spinner, StateBadge } from '../components/ui';
import { useIntent, useIntentAction, useNow } from '../hooks/data';
import { dateTime } from '../lib/format';
import { CATEGORY_ICON, CATEGORY_LABEL } from '../lib/states';

export function IntentPage() {
  const { id } = useParams();
  const { data: intent, isLoading, error } = useIntent(id);
  const now = useNow();
  const pause = useIntentAction(() => api.pause(id!));
  const cancel = useIntentAction(() => api.cancel(id!));

  if (isLoading) return <div className="page"><Spinner /></div>;
  if (error || !intent) return <div className="page"><ErrorNote error={error ?? 'Not found'} /><Link to="/">← Back</Link></div>;

  const si = intent.structured_intent;
  const pair = comparePair(intent);
  const actions = intent.available_actions ?? [];

  return (
    <div className="page">
      <Link to="/" className="back">← All intentions</Link>
      <header className="intent-head">
        <div>
          <Eyebrow>
            {CATEGORY_ICON[si.category ?? 'other']} {CATEGORY_LABEL[si.category ?? 'other']} · {si.department}
            {intent.complaint_reference && <> · Ref <code>{intent.complaint_reference}</code></>}
          </Eyebrow>
          <h2>{intent.title}</h2>
          <p className="muted">
            {si.location?.landmark ?? 'Location pending'} · reported {dateTime(intent.created_at)} · issue for {si.duration}
          </p>
        </div>
        <div className="intent-head-side">
          <StateBadge state={intent.state} />
          {intent.escalated && <span className="badge tone-danger">Escalated</span>}
          <div className="row">
            {actions.includes('pause') && <button className="ghost small" onClick={() => pause.mutate(undefined)} type="button">Pause</button>}
            {actions.includes('cancel') && (
              <button className="ghost small danger-text" onClick={() => cancel.mutate(undefined)} type="button">Cancel</button>
            )}
            <Link className="ghost small" to={`/proof/${intent.id}`}>Proof card ↗</Link>
          </div>
        </div>
      </header>

      <Stepper intent={intent} />

      <div className="detail-grid">
        <div className="detail-main">
          <NextStep intent={intent} now={now} />

          {pair && (
            <Section eyebrow="Evidence" title="Before vs. latest">
              <CompareSlider
                before={pair[0]}
                after={pair[1]}
                labels={['Your report', pair[1].source === 'authority' ? 'Authority photo' : 'Follow-up']}
              />
            </Section>
          )}

          {Object.keys(intent.documents ?? {}).length > 0 && (
            <Section eyebrow="Drafted for you" title="Letters">
              <Documents documents={intent.documents ?? {}} />
            </Section>
          )}

          {(intent.proof_checks ?? []).length > 1 && (
            <Section eyebrow="History" title="All proof checks">
              <div className="stack">{intent.proof_checks!.map((c) => <VerdictCard key={c.id} check={c} />)}</div>
            </Section>
          )}
        </div>

        <div className="detail-side">
          <Section eyebrow="Evidence vault" title={`${intent.evidence?.length ?? 0} items`}>
            {(intent.evidence ?? []).length ? <EvidenceGrid evidence={intent.evidence!} checks={intent.proof_checks} /> : <Empty>No evidence yet.</Empty>}
          </Section>
          {si.location?.latitude != null && (
            <Section eyebrow="Location" title={si.location.landmark ?? 'Pinned location'}>
              <IntentMap intents={[intent]} height={200} zoom={16} />
            </Section>
          )}
          <Section eyebrow="Audit trail" title="Timeline">
            <Timeline events={intent.timeline ?? []} now={now} />
          </Section>
        </div>
      </div>
    </div>
  );
}
