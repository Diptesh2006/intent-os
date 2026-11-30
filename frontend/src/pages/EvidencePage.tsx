import { Link } from 'react-router-dom';
import { EvidenceGrid } from '../components/Evidence';
import { Empty, ErrorNote, Eyebrow, Spinner, StateBadge } from '../components/ui';
import { useIntents } from '../hooks/data';

export function EvidencePage() {
  const { data: intents, isLoading, error } = useIntents();
  const withEvidence = (intents ?? []).filter((i) => (i.evidence ?? []).length);
  return (
    <div className="page">
      <header className="page-head">
        <div>
          <Eyebrow>Evidence vault</Eyebrow>
          <h2>Every photo, fingerprinted</h2>
          <p className="muted">Each file is stored with a SHA-256 fingerprint and capture time, so the record can't be quietly swapped.</p>
        </div>
      </header>
      {isLoading ? <Spinner /> : error ? <ErrorNote error={error} /> : withEvidence.length === 0 ? <Empty>No evidence yet.</Empty> : (
        withEvidence.map((i) => (
          <section key={i.id} className="section">
            <div className="section-head">
              <h3><Link to={`/intents/${i.id}`}>{i.title}</Link></h3>
              <StateBadge state={i.state} />
            </div>
            <EvidenceGrid evidence={i.evidence!} checks={i.proof_checks} />
          </section>
        ))
      )}
    </div>
  );
}
