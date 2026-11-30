import { useState } from 'react';
import type { Evidence, Intent, ProofCheck } from '../api/client';
import { dateTime } from '../lib/format';

const TYPE_LABEL: Record<string, string> = {
  initial_photograph: 'Your report',
  authority_resolution_photo: 'Authority photo',
  follow_up_photograph: 'Your follow-up',
};

const isImage = (e: Evidence) => (e.content_type ?? '').startsWith('image/');

/** Before photo and the most recent photo taken after it, for the comparison slider. */
export function comparePair(intent: Intent): [Evidence, Evidence] | null {
  const images = (intent.evidence ?? []).filter(isImage);
  const before = images.find((e) => e.evidence_type === 'initial_photograph');
  const after = [...images].reverse().find((e) => e !== before);
  return before && after ? [before, after] : null;
}

export function CompareSlider({ before, after, labels = ['Before', 'After'] }: {
  before: Evidence;
  after: Evidence;
  labels?: [string, string];
}) {
  const [pos, setPos] = useState(50);
  return (
    <div className="compare">
      <img src={after.url} alt={labels[1]} />
      <div className="compare-before" style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}>
        <img src={before.url} alt={labels[0]} />
      </div>
      <div className="compare-line" style={{ left: `${pos}%` }} />
      <span className="compare-tag left">{labels[0]}</span>
      <span className="compare-tag right">{labels[1]}</span>
      <input
        type="range"
        min={0}
        max={100}
        value={pos}
        onChange={(e) => setPos(Number(e.target.value))}
        aria-label="Compare before and after"
      />
    </div>
  );
}

export function EvidenceGrid({ evidence, checks = [] }: { evidence: Evidence[]; checks?: ProofCheck[] }) {
  const [open, setOpen] = useState<Evidence | null>(null);
  // checks are newest first, so this is the latest verdict that looked at this photo.
  const verdictFor = (e: Evidence) => checks.find((c) => c.evidence_ids.includes(e.id));
  return (
    <>
      <div className="evidence-grid">
        {evidence.map((e) => {
          const verdict = e.source === 'authority' ? verdictFor(e) : undefined;
          return (
            <button key={e.id} className="evidence-tile" onClick={() => setOpen(e)} type="button">
              {isImage(e) ? <img src={e.url} alt={e.file_name ?? e.evidence_type} loading="lazy" /> : <div className="file-icon">📄</div>}
              <span className={`evidence-source src-${e.source}`}>{TYPE_LABEL[e.evidence_type] ?? e.evidence_type.replaceAll('_', ' ')}</span>
              {verdict && <span className={`evidence-verdict verdict-${verdict.verdict.toLowerCase()}`}>{verdict.verdict}</span>}
              <small>{dateTime(e.captured_at)}</small>
            </button>
          );
        })}
      </div>
      {open && (
        <div className="lightbox" role="dialog" aria-modal="true" onClick={() => setOpen(null)}>
          <figure onClick={(ev) => ev.stopPropagation()}>
            {isImage(open) ? <img src={open.url} alt={open.file_name ?? ''} /> : <a href={open.url}>Open file</a>}
            <figcaption>
              <strong>{TYPE_LABEL[open.evidence_type] ?? open.evidence_type}</strong> · {dateTime(open.captured_at)}
              {open.sha256 && <code title="SHA-256 fingerprint">sha256 {open.sha256.slice(0, 16)}…</code>}
              {open.meta?.taken_at ? <span>EXIF time {String(open.meta.taken_at)}</span> : null}
            </figcaption>
            <button className="ghost" onClick={() => setOpen(null)} type="button">Close</button>
          </figure>
        </div>
      )}
    </>
  );
}

export function VerdictCard({ check }: { check: ProofCheck }) {
  const tone = check.verdict === 'VERIFIED' ? 'success' : check.verdict === 'UNVERIFIED' ? 'danger' : 'warn';
  const headline =
    check.verdict === 'VERIFIED' ? 'The evidence shows it is fixed'
      : check.verdict === 'UNVERIFIED' ? 'The evidence does not prove it is fixed'
        : 'The evidence is inconclusive';
  return (
    <div className={`verdict tone-${tone}`}>
      <div className="verdict-head">
        <span className="verdict-label">{check.verdict}</span>
        <span className="verdict-conf">{Math.round(check.confidence * 100)}% confidence</span>
      </div>
      <h4>{headline}</h4>
      <ul>
        {check.observations.map((o) => <li key={o}>{o}</li>)}
      </ul>
      <small className="muted">
        {check.provider.startsWith('nrouter') ? `Vision model · ${check.provider.slice(8)}` : 'Offline proof engine'} · {dateTime(check.created_at)}
      </small>
    </div>
  );
}
