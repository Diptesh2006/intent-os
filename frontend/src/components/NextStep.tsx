import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Intent, type Location } from '../api/client';
import { useIntentAction } from '../hooks/data';
import { relativeTime } from '../lib/format';
import { STATE_INFO } from '../lib/states';
import { PinPicker } from './MapView';
import { VerdictCard } from './Evidence';
import { ErrorNote, Eyebrow } from './ui';

function PhotoButton({ intent, type, label }: { intent: Intent; type: string; label: string }) {
  const upload = useIntentAction((file: File) => api.uploadEvidence(intent.id, file, type));
  return (
    <label className={`ghost file-btn ${upload.isPending ? 'busy' : ''}`}>
      {upload.isPending ? 'Uploading…' : label}
      <input type="file" accept="image/*" capture="environment" hidden onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />
      <ErrorNote error={upload.error} />
    </label>
  );
}

function NeedsInformation({ intent }: { intent: Intent }) {
  const missing = intent.structured_intent.missing_information ?? [];
  const loc: Partial<Location> = intent.structured_intent.location ?? {};
  const [landmark, setLandmark] = useState(loc.landmark ?? '');
  const [pin, setPin] = useState<{ latitude?: number; longitude?: number }>({
    latitude: loc.latitude ?? undefined,
    longitude: loc.longitude ?? undefined,
  });
  const clarify = useIntentAction(() => api.clarify(intent.id, { landmark: landmark || undefined, ...pin }));
  return (
    <div className="next-body">
      <p>ProofLoop needs a little more before it can draft the complaint.</p>
      {missing.includes('location') && (
        <div className="stack">
          <label className="field">
            <span>Where is it?</span>
            <input value={landmark} onChange={(e) => setLandmark(e.target.value)} placeholder="Landmark or address" />
          </label>
          <PinPicker value={pin} onChange={(latitude, longitude) => setPin({ latitude, longitude })} height={180} />
          <button className="primary" disabled={!landmark && pin.latitude == null} onClick={() => clarify.mutate(undefined)} type="button">
            {clarify.isPending ? 'Saving…' : 'Save location'}
          </button>
          <ErrorNote error={clarify.error} />
        </div>
      )}
      {missing.includes('initial_photograph') && (
        <div className="stack">
          <p className="muted">A photo of the problem is the baseline the proof engine compares every later photo against.</p>
          <PhotoButton intent={intent} type="initial_photograph" label="📷 Add a photo of the problem" />
        </div>
      )}
    </div>
  );
}

export function NextStep({ intent, now }: { intent: Intent; now: Date }) {
  const id = intent.id;
  const approve = useIntentAction(() => api.approve(id));
  const execute = useIntentAction(() => api.execute(id));
  const verify = useIntentAction((ok: boolean) => api.verify(id, ok));
  const followUp = useIntentAction(() => api.followUp(id));
  const resume = useIntentAction(() => api.resume(id));
  const pending = approve.isPending || execute.isPending || verify.isPending || followUp.isPending || resume.isPending;
  const error = approve.error ?? execute.error ?? verify.error ?? followUp.error ?? resume.error;
  const info = STATE_INFO[intent.state];
  const dept = intent.structured_intent.department;
  const check = intent.proof_checks?.[0];

  let body: React.ReactNode;
  switch (intent.state) {
    case 'NEEDS_INFORMATION':
      body = <NeedsInformation intent={intent} />;
      break;
    case 'AWAITING_APPROVAL':
      body = (
        <div className="next-body">
          <p>Read the complaint draft below. Nothing is sent until you approve it.</p>
          <button className="primary big" onClick={() => approve.mutate(undefined)} disabled={pending} type="button">
            {approve.isPending ? 'Approving…' : 'Approve plan and complaint'}
          </button>
        </div>
      );
      break;
    case 'READY_TO_SUBMIT':
      body = (
        <div className="next-body">
          <p>Ready to file with <strong>{dept}</strong>. ProofLoop will track the reference and the deadline.</p>
          <button className="primary big" onClick={() => execute.mutate(undefined)} disabled={pending} type="button">
            {execute.isPending ? 'Filing…' : `File complaint with ${dept}`}
          </button>
        </div>
      );
      break;
    case 'SUBMITTED':
    case 'ACKNOWLEDGED':
    case 'IN_PROGRESS':
      body = (
        <div className="next-body">
          <p>
            The authority has the complaint <code>{intent.complaint_reference}</code>. ProofLoop is watching for a response.
          </p>
          {intent.sla_due_at && (
            <p className={`deadline ${intent.escalated ? 'late' : ''}`}>
              {intent.escalated ? '⚠ Deadline missed. Escalated to the zonal commissioner' : `Resolution due ${relativeTime(intent.sla_due_at, now)}`}
            </p>
          )}
        </div>
      );
      break;
    case 'AWAITING_USER_VERIFICATION':
      body = (
        <div className="next-body">
          <div className="claim-vs-proof">
            <div className="claim">
              <Eyebrow>Authority says</Eyebrow>
              <strong>Resolved ✓</strong>
            </div>
            <div className={`proof verdict-${(check?.verdict ?? 'inconclusive').toLowerCase()}`}>
              <Eyebrow>Proof says</Eyebrow>
              <strong>{check?.verdict === 'VERIFIED' ? 'Fixed ✓' : check?.verdict === 'UNVERIFIED' ? 'Not proven ✗' : 'Unclear ?'}</strong>
            </div>
          </div>
          {check && <VerdictCard check={check} />}
          <p>You have the final word. Is it actually fixed?</p>
          <div className="row">
            <button className="primary" onClick={() => verify.mutate(true)} disabled={pending} type="button">Yes, it's fixed</button>
            <button className="danger" onClick={() => verify.mutate(false)} disabled={pending} type="button">No, still broken</button>
            <PhotoButton intent={intent} type="follow_up_photograph" label="📷 Add my own photo" />
          </div>
        </div>
      );
      break;
    case 'FOLLOW_UP_REQUIRED':
    case 'VERIFICATION_FAILED':
      body = (
        <div className="next-body">
          <p>
            <strong>The official resolution didn't hold up.</strong> {intent.verification?.reason as string | undefined}
          </p>
          <p className="muted">ProofLoop will draft a reopening request that cites the reference, the dates and the evidence.</p>
          <button className="primary big" onClick={() => followUp.mutate(undefined)} disabled={pending} type="button">
            {followUp.isPending ? 'Drafting…' : 'Approve reopening request'}
          </button>
        </div>
      );
      break;
    case 'REOPEN_REQUESTED':
      body = (
        <div className="next-body">
          <p>The reopening request is drafted (see Letters). Send it to {dept}?</p>
          <button className="primary big" onClick={() => execute.mutate(undefined)} disabled={pending} type="button">
            {execute.isPending ? 'Sending…' : 'Send reopening request'}
          </button>
        </div>
      );
      break;
    case 'VERIFIED_COMPLETE':
      body = (
        <div className="next-body">
          <p>
            <strong>Verified.</strong> The authority, the evidence and you all agree it's done.
          </p>
          <Link className="primary big" to={`/proof/${id}`}>Open the shareable proof card →</Link>
        </div>
      );
      break;
    case 'PAUSED':
      body = (
        <div className="next-body">
          <p>Paused. ProofLoop is not following up on this intention.</p>
          <button className="primary" onClick={() => resume.mutate(undefined)} disabled={pending} type="button">Resume</button>
        </div>
      );
      break;
    default:
      body = <div className="next-body"><p>{info.next}.</p></div>;
  }

  return (
    <section className={`next-step tone-${info.tone}`} aria-live="polite">
      <Eyebrow>{info.needsYou ? 'Your move' : 'What happens next'}</Eyebrow>
      <h3>{info.next}</h3>
      {body}
      <ErrorNote error={error} />
    </section>
  );
}
