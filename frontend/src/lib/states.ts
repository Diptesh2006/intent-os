import type { Intent, State } from '../api/client';

export type Tone = 'neutral' | 'info' | 'warn' | 'danger' | 'success' | 'muted';

interface StateInfo {
  label: string;
  tone: Tone;
  /** What happens next, from the citizen's point of view. */
  next: string;
  /** Whether the citizen needs to act. */
  needsYou: boolean;
}

export const STATE_INFO: Record<State, StateInfo> = {
  DRAFT: { label: 'Draft', tone: 'neutral', next: 'Finish describing the issue', needsYou: true },
  NEEDS_INFORMATION: { label: 'Needs information', tone: 'warn', next: 'Add the missing details', needsYou: true },
  AWAITING_APPROVAL: { label: 'Awaiting approval', tone: 'info', next: 'Review and approve the plan', needsYou: true },
  READY_TO_SUBMIT: { label: 'Ready to file', tone: 'info', next: 'File the complaint', needsYou: true },
  SUBMITTED: { label: 'Filed', tone: 'neutral', next: 'Waiting for acknowledgement', needsYou: false },
  ACKNOWLEDGED: { label: 'Acknowledged', tone: 'neutral', next: 'Authority is working on it', needsYou: false },
  IN_PROGRESS: { label: 'In progress', tone: 'neutral', next: 'Crew is on the job', needsYou: false },
  AUTHORITY_MARKED_RESOLVED: { label: 'Marked resolved', tone: 'warn', next: 'Checking the evidence', needsYou: false },
  AWAITING_USER_VERIFICATION: { label: 'Check the outcome', tone: 'warn', next: 'Tell us if it is really fixed', needsYou: true },
  VERIFICATION_FAILED: { label: 'Not verified', tone: 'danger', next: 'Request reopening', needsYou: true },
  FOLLOW_UP_REQUIRED: { label: 'Proof failed', tone: 'danger', next: 'Approve the reopening request', needsYou: true },
  REOPEN_REQUESTED: { label: 'Reopen requested', tone: 'warn', next: 'Send the reopening request', needsYou: true },
  VERIFIED_COMPLETE: { label: 'Verified complete', tone: 'success', next: 'Outcome verified', needsYou: false },
  PAUSED: { label: 'Paused', tone: 'muted', next: 'Resume when ready', needsYou: true },
  CANCELLED: { label: 'Cancelled', tone: 'muted', next: 'Closed without outcome', needsYou: false },
};

export const STEPS = ['Reported', 'Approved', 'Filed', 'Authority response', 'Proof check', 'Verified'] as const;

const STEP_OF: Partial<Record<State, number>> = {
  DRAFT: 0,
  NEEDS_INFORMATION: 0,
  AWAITING_APPROVAL: 0,
  READY_TO_SUBMIT: 1,
  SUBMITTED: 2,
  ACKNOWLEDGED: 2,
  IN_PROGRESS: 3,
  REOPEN_REQUESTED: 3,
  AUTHORITY_MARKED_RESOLVED: 4,
  AWAITING_USER_VERIFICATION: 4,
  VERIFICATION_FAILED: 4,
  FOLLOW_UP_REQUIRED: 4,
  VERIFIED_COMPLETE: 5,
};

/** Index of the current step in STEPS. Paused/cancelled intents report the step they stopped at. */
export function stepIndex(intent: Pick<Intent, 'state' | 'paused_from' | 'timeline'>): number {
  const state = intent.state === 'PAUSED' ? intent.paused_from ?? 'AWAITING_APPROVAL' : intent.state;
  if (state === 'CANCELLED') {
    const last = (intent.timeline ?? []).find((e) => e.previous_state && e.previous_state !== 'CANCELLED');
    return STEP_OF[(last?.previous_state ?? 'DRAFT') as State] ?? 0;
  }
  return STEP_OF[state] ?? 0;
}

export function progress(intent: Pick<Intent, 'state' | 'paused_from' | 'timeline'>): number {
  if (intent.state === 'VERIFIED_COMPLETE') return 100;
  return Math.round(((stepIndex(intent) + 0.5) / STEPS.length) * 100);
}

export function reopenCount(intent: Pick<Intent, 'timeline'>): number {
  return (intent.timeline ?? []).filter((e) => e.event_type === 'REOPENING_APPROVED').length;
}

export const CATEGORY_LABEL: Record<string, string> = {
  streetlight: 'Streetlight',
  pothole: 'Pothole',
  garbage: 'Garbage',
  water_leak: 'Water leak',
  drainage: 'Drainage',
  other: 'Civic issue',
};

export const CATEGORY_ICON: Record<string, string> = {
  streetlight: '💡',
  pothole: '🕳️',
  garbage: '🗑️',
  water_leak: '💧',
  drainage: '🌊',
  other: '📍',
};

export function eventLabel(eventType: string): string {
  const labels: Record<string, string> = {
    INTENT_CREATED: 'Intention captured',
    INFORMATION_ADDED: 'Details added',
    INFORMATION_COMPLETE: 'All details in place',
    WORKFLOW_APPROVED: 'Plan approved',
    COMPLAINT_SUBMITTED: 'Complaint filed',
    COMPLAINT_ACKNOWLEDGED: 'Authority acknowledged',
    CREW_ASSIGNED: 'Crew assigned',
    AUTHORITY_MARKED_RESOLVED: 'Authority marked it resolved',
    AUTHORITY_MARKED_REPAIRED: 'Authority reports repair',
    PROOF_CHECK_COMPLETED: 'Proof check',
    OUTCOME_VERIFIED: 'Outcome verified',
    VERIFICATION_FAILED: 'Resolution rejected',
    REOPENING_APPROVED: 'Reopening approved',
    REOPEN_ACCEPTED: 'Complaint reopened',
    EVIDENCE_UPLOADED: 'Evidence added',
    SLA_BREACHED: 'Deadline missed · escalated',
    INTENT_PAUSED: 'Paused',
    INTENT_RESUMED: 'Resumed',
    INTENT_CANCELLED: 'Cancelled',
  };
  return labels[eventType] ?? eventType.replaceAll('_', ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
}
