import { describe, expect, it } from 'vitest';
import type { Intent } from '../api/client';
import { nextBeat } from '../components/DirectorPanel';
import { milestones } from '../pages/ProofPage';

const base = { id: 'x', timeline: [], proof_checks: [] } as unknown as Intent;

describe('director beats', () => {
  it('drives the whole story to the end', () => {
    expect(nextBeat({ ...base, state: 'AWAITING_APPROVAL' })?.label).toMatch(/approves/);
    expect(nextBeat({ ...base, state: 'ACKNOWLEDGED' })?.label).toMatch(/resolved/);
    expect(nextBeat({ ...base, state: 'IN_PROGRESS' })?.label).toMatch(/repair/);
    expect(nextBeat({ ...base, state: 'VERIFIED_COMPLETE' })).toBeNull();
  });

  it('follows the proof verdict when verifying', () => {
    const failed = { ...base, state: 'AWAITING_USER_VERIFICATION', proof_checks: [{ verdict: 'UNVERIFIED' }] } as unknown as Intent;
    const passed = { ...base, state: 'AWAITING_USER_VERIFICATION', proof_checks: [{ verdict: 'VERIFIED' }] } as unknown as Intent;
    expect(nextBeat(failed)?.label).toMatch(/rejects/);
    expect(nextBeat(passed)?.label).toMatch(/confirms/);
  });
});

describe('proof card milestones', () => {
  it('lists key events oldest first', () => {
    const e = (event_type: string, created_at: string, payload = {}) => ({ event_type, created_at, payload, source: 's', new_state: 'X', previous_state: null });
    const intent = {
      ...base,
      // timeline arrives newest first from the API
      timeline: [
        e('OUTCOME_VERIFIED', '2026-11-05'),
        e('PROOF_CHECK_COMPLETED', '2026-11-03', { verdict: 'UNVERIFIED' }),
        e('WORKFLOW_APPROVED', '2026-11-02'),
        e('INTENT_CREATED', '2026-11-01'),
      ],
    } as unknown as Intent;
    expect(milestones(intent).map((m) => m.label)).toEqual(['Reported', 'Proof: not fixed', 'Verified fixed']);
  });
});
