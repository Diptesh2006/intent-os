import { useEffect, useRef, useState } from 'react';
import { useMatch, useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { api, type Intent } from '../api/client';
import { keys, useIntent } from '../hooks/data';
import { StateBadge } from './ui';

const HERO = 'demo-streetlight';

const EVENT_LABEL: Record<string, string> = {
  assign: 'Assign crew',
  false_resolution: 'Mark resolved (bad photo)',
  final_repair: 'Mark repaired (real fix)',
};

/** The next step of the demo story for an intention, from whichever side (citizen or authority) acts next. */
export function nextBeat(i: Intent): { label: string; run: () => Promise<Intent> } | null {
  switch (i.state) {
    case 'AWAITING_APPROVAL':
      return { label: 'Citizen approves the plan', run: () => api.approve(i.id) };
    case 'READY_TO_SUBMIT':
      return { label: 'File the complaint', run: () => api.execute(i.id) };
    case 'ACKNOWLEDGED':
      return { label: 'Authority marks it resolved', run: () => api.authorityEvent(i.id, 'false_resolution') };
    case 'IN_PROGRESS':
      return { label: 'Authority completes the repair', run: () => api.authorityEvent(i.id, 'final_repair') };
    case 'AWAITING_USER_VERIFICATION': {
      const ok = i.proof_checks?.[0]?.verdict === 'VERIFIED';
      return { label: ok ? 'Citizen confirms it is fixed' : 'Citizen rejects: still broken', run: () => api.verify(i.id, ok) };
    }
    case 'FOLLOW_UP_REQUIRED':
      return { label: 'Citizen approves reopening', run: () => api.followUp(i.id) };
    case 'REOPEN_REQUESTED':
      return { label: 'Send reopening request', run: () => api.execute(i.id) };
    case 'PAUSED':
      return { label: 'Resume', run: () => api.resume(i.id) };
    default:
      return null;
  }
}

export function DirectorPanel({ open, onClose }: { open: boolean; onClose: () => void }) {
  const match = useMatch('/intents/:id');
  const targetId = match?.params.id ?? HERO;
  const { data: intent } = useIntent(targetId);
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const playingRef = useRef(false);

  const apply = (updated: Intent) => {
    qc.setQueryData(keys.intent(updated.id), updated);
    qc.invalidateQueries({ queryKey: keys.intents });
  };

  async function run(label: string, fn: () => Promise<unknown>) {
    setBusy(true);
    setNote(null);
    try {
      const result = await fn();
      if (result && typeof result === 'object' && 'state' in result) apply(result as Intent);
      setNote(label);
    } catch (e) {
      setNote(e instanceof Error ? e.message : String(e));
      playingRef.current = false;
      setPlaying(false);
    } finally {
      setBusy(false);
    }
  }

  // Autopilot: take one beat every few seconds until there is nothing left to do.
  useEffect(() => {
    playingRef.current = playing;
    if (!playing || !intent || busy) return;
    const beat = nextBeat(intent);
    if (!beat) {
      setPlaying(false);
      return;
    }
    const t = setTimeout(() => playingRef.current && run(beat.label, beat.run), 3200);
    return () => clearTimeout(t);
  }, [playing, intent, busy]);

  if (!open) return null;
  const beat = intent ? nextBeat(intent) : null;

  return (
    <aside className="director" aria-label="Demo director">
      <header>
        <strong>🎬 Demo director</strong>
        <button className="ghost small" onClick={onClose} aria-label="Close director" type="button">×</button>
      </header>
      {intent ? (
        <>
          <div className="director-target">
            <span>{intent.title}</span>
            <StateBadge state={intent.state} />
          </div>
          <div className="director-row">
            <button className="primary" disabled={!beat || busy || playing} onClick={() => beat && run(beat.label, beat.run)} type="button">
              ▶ {beat ? beat.label : 'Story complete'}
            </button>
            <button className="ghost" disabled={!beat} onClick={() => setPlaying((p) => !p)} type="button">
              {playing ? '❚❚ Stop' : '⏵⏵ Autoplay'}
            </button>
          </div>
          {(intent.authority_events ?? []).length > 0 && (
            <>
              <small className="eyebrow">Authority</small>
              <div className="director-row wrap">
                {(intent.authority_events ?? []).map((ev) => (
                  <button key={ev} className="ghost small" disabled={busy} onClick={() => run(EVENT_LABEL[ev] ?? ev, () => api.authorityEvent(intent.id, ev))} type="button">
                    {EVENT_LABEL[ev] ?? ev}
                  </button>
                ))}
              </div>
            </>
          )}
        </>
      ) : (
        <p className="muted">Open an intention to direct it.</p>
      )}
      <small className="eyebrow">Time</small>
      <div className="director-row wrap">
        {[24, 72].map((h) => (
          <button key={h} className="ghost small" disabled={busy} type="button"
            onClick={() => run(`Fast-forwarded ${h} h`, async () => {
              const r = await api.fastForward(h);
              await qc.invalidateQueries();
              if (r.escalated.length) setTimeout(() => setNote(`Fast-forwarded ${h} h · ${r.escalated.length} escalated`));
            })}>
            +{h} h
          </button>
        ))}
        <button className="ghost small danger-text" disabled={busy} type="button"
          onClick={() => run('Demo reset', async () => {
            setPlaying(false);
            await api.reset();
            await qc.invalidateQueries();
            navigate(`/intents/${HERO}`);
          })}>
          ↺ Reset demo
        </button>
      </div>
      {note && <p className="director-note">{note}</p>}
      <small className="muted">Shift + D toggles this panel</small>
    </aside>
  );
}
