import type { Intent } from '../api/client';
import { STEPS, reopenCount, stepIndex } from '../lib/states';

export function Stepper({ intent }: { intent: Intent }) {
  const current = stepIndex(intent);
  const done = intent.state === 'VERIFIED_COMPLETE';
  const failed = intent.state === 'FOLLOW_UP_REQUIRED' || intent.state === 'VERIFICATION_FAILED';
  const reopened = reopenCount(intent);
  return (
    <ol className="stepper">
      {STEPS.map((label, i) => {
        const status = done || i < current ? 'done' : i === current ? (failed ? 'failed' : 'current') : 'todo';
        return (
          <li key={label} className={`step ${status}`} aria-current={status === 'current' ? 'step' : undefined}>
            <span className="step-dot">{status === 'done' ? '✓' : status === 'failed' ? '!' : i + 1}</span>
            <span className="step-label">
              {label}
              {label === 'Authority response' && reopened > 0 && <em> · reopened ×{reopened}</em>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
