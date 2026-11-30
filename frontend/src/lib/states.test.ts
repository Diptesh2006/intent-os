import { describe, expect, it } from 'vitest';
import type { Intent, State } from '../api/client';
import { STATE_INFO, STEPS, progress, reopenCount, stepIndex } from './states';
import { relativeTime } from './format';

const ev = (event_type: string, previous_state: string | null = null) => ({
  event_type, previous_state, new_state: 'X', payload: {}, source: 'user', created_at: '2026-11-30T00:00:00Z',
});

const intent = (state: State, extra: Partial<Intent> = {}) =>
  ({ state, paused_from: null, timeline: [], ...extra }) as unknown as Intent;

describe('state mapping', () => {
  it('has info for every backend state', () => {
    const states: State[] = [
      'DRAFT', 'NEEDS_INFORMATION', 'AWAITING_APPROVAL', 'READY_TO_SUBMIT', 'SUBMITTED', 'ACKNOWLEDGED', 'IN_PROGRESS',
      'AUTHORITY_MARKED_RESOLVED', 'AWAITING_USER_VERIFICATION', 'VERIFICATION_FAILED', 'FOLLOW_UP_REQUIRED',
      'REOPEN_REQUESTED', 'VERIFIED_COMPLETE', 'PAUSED', 'CANCELLED',
    ];
    for (const s of states) expect(STATE_INFO[s].label).toBeTruthy();
  });

  it('places states on the stepper in order', () => {
    expect(stepIndex(intent('AWAITING_APPROVAL'))).toBe(0);
    expect(stepIndex(intent('ACKNOWLEDGED'))).toBe(2);
    expect(stepIndex(intent('FOLLOW_UP_REQUIRED'))).toBe(4);
    expect(stepIndex(intent('VERIFIED_COMPLETE'))).toBe(STEPS.length - 1);
    expect(progress(intent('VERIFIED_COMPLETE'))).toBe(100);
  });

  it('keeps paused intents at the step they paused on', () => {
    expect(stepIndex(intent('PAUSED', { paused_from: 'IN_PROGRESS' }))).toBe(3);
  });

  it('counts reopenings', () => {
    expect(reopenCount(intent('IN_PROGRESS', { timeline: [ev('REOPENING_APPROVED'), ev('X'), ev('REOPENING_APPROVED')] } as Partial<Intent>))).toBe(2);
  });
});

describe('relativeTime', () => {
  const now = new Date('2026-11-30T12:00:00Z');
  it('formats past and future', () => {
    expect(relativeTime('2026-11-30T11:59:50Z', now)).toBe('just now');
    expect(relativeTime('2026-11-30T09:00:00Z', now)).toBe('3 hours ago');
    expect(relativeTime('2026-11-25T12:00:00Z', now)).toBe('5 days ago');
    expect(relativeTime('2026-12-03T12:00:00Z', now)).toBe('in 3 days');
  });
});
