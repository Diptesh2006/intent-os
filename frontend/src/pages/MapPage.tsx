import { IntentMap } from '../components/MapView';
import { ErrorNote, Eyebrow, Spinner } from '../components/ui';
import { useIntents } from '../hooks/data';
import { STATE_INFO, type Tone } from '../lib/states';

const LEGEND: [Tone, string][] = [
  ['info', 'Waiting on you'],
  ['neutral', 'With the authority'],
  ['warn', 'Check the outcome'],
  ['danger', 'Proof failed'],
  ['success', 'Verified'],
];

export function MapPage() {
  const { data: intents, isLoading, error } = useIntents();
  return (
    <div className="page">
      <header className="page-head">
        <div>
          <Eyebrow>Neighbourhood</Eyebrow>
          <h2>Every intention, on the map</h2>
        </div>
      </header>
      {isLoading ? <Spinner /> : error ? <ErrorNote error={error} /> : <IntentMap intents={intents ?? []} height={560} />}
      <div className="legend">
        {LEGEND.map(([tone, label]) => (
          <span key={tone}><i className={`swatch tone-${tone}`} />{label}</span>
        ))}
        <span className="muted">{(intents ?? []).filter((i) => STATE_INFO[i.state].needsYou).length} need your attention</span>
      </div>
    </div>
  );
}
