import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { api, type CompiledIntent, type Location } from '../api/client';
import { keys, useStatus } from '../hooks/data';
import { useVoice } from '../hooks/useVoice';
import { CATEGORY_ICON, CATEGORY_LABEL } from '../lib/states';
import { PinPicker } from './MapView';
import { ErrorNote, Eyebrow } from './ui';

const EXAMPLES = [
  'The streetlight opposite the bus stop on 6th Main has been off for a week. Please keep following up until it is actually fixed.',
  'There is a deep pothole near the school gate on 80 Feet Road for ten days. Photo attached.',
  'Garbage is piling up outside the park entrance on CMH Road for five days.',
];

export const STEP_LABEL: Record<string, string> = {
  collect_information: 'Collect details and evidence',
  draft_complaint: 'Draft a formal complaint',
  obtain_approval: 'Get your approval',
  submit_complaint: 'File with the department',
  monitor_status: 'Track the authority response and deadline',
  verify_resolution_with_evidence: 'Check the resolution photo with the proof engine',
  follow_up_until_verified: 'Reopen and escalate until it is verified',
};

export function CaptureModal({ onClose }: { onClose: () => void }) {
  const { data: status } = useStatus();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [text, setText] = useState('');
  const [plan, setPlan] = useState<CompiledIntent | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);
  const [busy, setBusy] = useState<'compile' | 'create' | null>(null);
  const [error, setError] = useState<unknown>(null);

  const voice = useVoice(!!status?.transcription, (t) => setText(t));
  const photoUrl = useMemo(() => (photo ? URL.createObjectURL(photo) : null), [photo]);
  useEffect(() => () => {
    if (photoUrl) URL.revokeObjectURL(photoUrl);
  }, [photoUrl]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  async function compile() {
    setError(null);
    setBusy('compile');
    try {
      setPlan(await api.compile(text.trim()));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }

  async function create() {
    if (!plan) return;
    setError(null);
    setBusy('create');
    try {
      let intent = await api.create(text.trim(), plan);
      if (photo) intent = await api.uploadEvidence(intent.id, photo, 'initial_photograph');
      qc.setQueryData(keys.intent(intent.id), intent);
      await qc.invalidateQueries({ queryKey: keys.intents });
      onClose();
      navigate(`/intents/${intent.id}`);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  }

  const loc: Partial<Location> = plan?.location ?? {};
  const needsPhoto = !!plan?.missing_information?.includes('initial_photograph') && !photo;
  const needsLocation = !!plan && !(loc.landmark || (loc.latitude != null && loc.longitude != null));
  const update = (patch: Partial<CompiledIntent>) => setPlan((p) => (p ? { ...p, ...patch } : p));
  const updateLoc = (patch: Partial<Location>) =>
    setPlan((p) => (p ? { ...p, location: { confirmed: false, ...p.location, ...patch } } : p));

  return (
    <div className="modal" role="dialog" aria-modal="true" aria-labelledby="capture-title" onClick={onClose}>
      <div className={`modal-box ${plan ? 'wide' : ''}`} onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close" type="button">×</button>

        {!plan ? (
          <>
            <Eyebrow>Intent compiler</Eyebrow>
            <h3 id="capture-title">What do you want to get done?</h3>
            <p className="muted">Speak naturally. ProofLoop turns your words into a plan and follows it through to a verified outcome.</p>

            {voice.mode !== 'none' && (
              <div className="voice">
                <button
                  type="button"
                  className={`mic ${voice.listening ? 'on' : ''}`}
                  style={{ ['--level' as string]: voice.level }}
                  onClick={voice.listening ? voice.stop : voice.start}
                  disabled={voice.busy}
                  aria-pressed={voice.listening}
                  aria-label={voice.listening ? 'Stop recording' : 'Start recording'}
                >
                  <span className="mic-core">{voice.busy ? '…' : voice.listening ? '■' : '●'}</span>
                </button>
                <div>
                  <strong>{voice.busy ? 'Transcribing…' : voice.listening ? 'Listening. Tap to stop' : 'Tap to speak'}</strong>
                  <small className="muted">
                    {voice.mode === 'server' ? 'Server speech-to-text' : 'On-device speech recognition'} · or type below
                  </small>
                </div>
              </div>
            )}
            {voice.error && <p className="hint warn">{voice.error}</p>}

            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="e.g. The streetlight near my house has not worked for five days…"
              rows={4}
              aria-label="Your intention"
            />
            <div className="examples">
              {EXAMPLES.map((ex) => (
                <button key={ex} type="button" className="chip-btn" onClick={() => setText(ex)}>{ex.slice(0, 46)}…</button>
              ))}
            </div>
            <ErrorNote error={error} />
            <button className="primary" onClick={compile} disabled={text.trim().length < 3 || busy === 'compile'} type="button">
              {busy === 'compile' ? 'Compiling…' : 'Compile into a plan →'}
            </button>
          </>
        ) : (
          <>
            <Eyebrow>
              Review the plan · {plan.compiled_by?.startsWith('nrouter') ? 'AI compiled' : 'Rules compiled'} ·{' '}
              {Math.round((plan.confidence ?? 0) * 100)}% confidence
            </Eyebrow>
            <h3 id="capture-title" className="title-row">
              <span aria-hidden>{CATEGORY_ICON[plan.category ?? 'other']}</span>
              <input className="title-input" value={plan.title} onChange={(e) => update({ title: e.target.value })} aria-label="Title" />
            </h3>
            <p className="muted quote">“{text}”</p>

            <div className="review-grid">
              <div className="review-col">
                <div className="field">
                  <span>Category</span>
                  <span className="static">{CATEGORY_LABEL[plan.category ?? 'other']} · {plan.department}</span>
                </div>
                <label className="field">
                  <span>Where {needsLocation && <em className="need">needed</em>}</span>
                  <input
                    value={loc.landmark ?? ''}
                    onChange={(e) => updateLoc({ landmark: e.target.value || null })}
                    placeholder="Landmark or address"
                    className={needsLocation ? 'missing' : ''}
                  />
                </label>
                <PinPicker value={loc} onChange={(latitude, longitude) => updateLoc({ latitude, longitude, confirmed: true })} height={170} />
                <div className="two">
                  <label className="field">
                    <span>How long</span>
                    <input value={plan.duration ?? ''} onChange={(e) => update({ duration: e.target.value })} />
                  </label>
                  <div className="field">
                    <span>Deadline</span>
                    <span className="static">{plan.sla_hours} h service level</span>
                  </div>
                </div>
                <label className="field">
                  <span>Done means</span>
                  <input value={plan.desired_outcome} onChange={(e) => update({ desired_outcome: e.target.value })} />
                </label>
                <label className={`field photo-input ${needsPhoto ? 'missing' : ''}`}>
                  <span>Photo of the problem {needsPhoto ? <em className="need">needed</em> : '(optional)'}</span>
                  <input type="file" accept="image/*" capture="environment" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
                  {photoUrl && <img src={photoUrl} alt="Selected" className="photo-preview" />}
                </label>
              </div>
              <div className="review-col plan">
                <strong>What ProofLoop will do</strong>
                <ol className="plan-steps">
                  {(plan.execution_steps ?? []).map((s) => <li key={s}>{STEP_LABEL[s] ?? s.replaceAll('_', ' ')}</li>)}
                </ol>
                <strong>It only counts as done when</strong>
                <ul className="checks">
                  <li>The authority marks it resolved</li>
                  <li>The resolution photo passes the proof check</li>
                  <li>You confirm it on site</li>
                </ul>
                <p className="hint">Nothing is filed until you approve the complaint on the next screen.</p>
              </div>
            </div>

            <ErrorNote error={error} />
            <div className="row-end">
              <button className="ghost" onClick={() => setPlan(null)} type="button">← Edit words</button>
              <button className="primary" onClick={create} disabled={busy === 'create'} type="button">
                {busy === 'create' ? 'Creating…' : needsPhoto || needsLocation ? 'Save and add details later →' : 'Create intention →'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
