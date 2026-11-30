import { useMemo } from 'react';
import { useIntents, useNow, useStatus } from '../hooks/data';
import { IntentCard } from '../components/IntentCard';
import { useOpenCapture } from '../components/Layout';
import { Timeline, type FeedItem } from '../components/Timeline';
import { Empty, ErrorNote, Eyebrow, Section, Spinner } from '../components/ui';
import { greeting } from '../lib/format';
import { STATE_INFO, reopenCount } from '../lib/states';

export function Home() {
  const { data: intents, isLoading, error } = useIntents();
  const { data: status } = useStatus();
  const now = useNow();
  const openCapture = useOpenCapture();

  const stats = useMemo(() => {
    const list = intents ?? [];
    return [
      { label: 'Needs you', value: list.filter((i) => STATE_INFO[i.state].needsYou).length, tone: 'info' },
      { label: 'With the authority', value: list.filter((i) => ['SUBMITTED', 'ACKNOWLEDGED', 'IN_PROGRESS'].includes(i.state)).length, tone: 'neutral' },
      { label: 'False closures caught', value: list.filter((i) => reopenCount(i) > 0).length, tone: 'danger' },
      { label: 'Verified outcomes', value: list.filter((i) => i.state === 'VERIFIED_COMPLETE').length, tone: 'success' },
    ];
  }, [intents]);

  const feed = useMemo<FeedItem[]>(
    () =>
      (intents ?? [])
        .flatMap((i) => (i.timeline ?? []).map((e) => ({ ...e, intentId: i.id, intentTitle: i.title })))
        .sort((a, b) => b.created_at.localeCompare(a.created_at)),
    [intents],
  );

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <Eyebrow>{now.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}{(status?.clock_offset_hours ?? 0) > 0 && ' · demo clock'}</Eyebrow>
          <h2>
            {greeting(now)}, <i>{status?.profile_name ?? 'there'}.</i>
          </h2>
        </div>
      </header>

      <section className="hero">
        <div>
          <Eyebrow>Your execution space</Eyebrow>
          <h3>
            Speak an intention.
            <br />
            <em>Get a verified outcome.</em>
          </h3>
          <p>ProofLoop files the complaint, tracks the deadline, and checks the evidence, because “resolved” on a portal isn't the same as fixed on your street.</p>
          <button onClick={openCapture} type="button">● &nbsp; Speak a new intention</button>
        </div>
        <button className="orb" onClick={openCapture} aria-label="Speak a new intention" type="button">
          <span>◎</span>
          <small>Ready to listen</small>
        </button>
      </section>

      <div className="stats">
        {stats.map((s) => (
          <div key={s.label} className={`stat tone-${s.tone}`}>
            <strong>{s.value}</strong>
            <span>{s.label}</span>
          </div>
        ))}
      </div>

      <Section eyebrow="Live workflows" title="Your intentions">
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorNote error={error} />
        ) : intents?.length ? (
          <div className="cards">
            {intents.map((i) => <IntentCard key={i.id} intent={i} now={now} />)}
          </div>
        ) : (
          <Empty>No intentions yet. Speak one to get started.</Empty>
        )}
      </Section>

      <Section eyebrow="What happened" title="Recent activity">
        {feed.length ? <Timeline events={feed} now={now} limit={10} /> : <Empty>Nothing yet.</Empty>}
      </Section>
    </div>
  );
}
