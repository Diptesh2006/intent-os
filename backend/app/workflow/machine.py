"""The ProofLoop state machine.

Every state change goes through this table. An action that is not listed for the
current state raises InvalidTransition, which the API turns into HTTP 409.
"""
from .states import State as S


class InvalidTransition(Exception):
    def __init__(self, state: S, action: str):
        self.state, self.action = state, action
        super().__init__(f"Action '{action}' is not allowed while the intention is {state.value}")


TRANSITIONS: dict[str, dict[S, S]] = {
    'clarify_complete': {S.NEEDS_INFORMATION: S.AWAITING_APPROVAL},
    'approve': {S.AWAITING_APPROVAL: S.READY_TO_SUBMIT},
    'submit': {S.READY_TO_SUBMIT: S.SUBMITTED},
    'acknowledge': {S.SUBMITTED: S.ACKNOWLEDGED},
    'assign': {S.ACKNOWLEDGED: S.IN_PROGRESS},
    'authority_resolve': {
        S.ACKNOWLEDGED: S.AWAITING_USER_VERIFICATION,
        S.IN_PROGRESS: S.AWAITING_USER_VERIFICATION,
        S.REOPEN_REQUESTED: S.AWAITING_USER_VERIFICATION,
    },
    'confirm': {S.AWAITING_USER_VERIFICATION: S.VERIFIED_COMPLETE},
    'reject': {S.AWAITING_USER_VERIFICATION: S.FOLLOW_UP_REQUIRED},
    'request_reopen': {S.FOLLOW_UP_REQUIRED: S.REOPEN_REQUESTED},
    'reopen_accepted': {S.REOPEN_REQUESTED: S.IN_PROGRESS},
}

TERMINAL = {S.VERIFIED_COMPLETE, S.CANCELLED}


def next_state(state: S, action: str, paused_from: S | None = None) -> S:
    if action == 'pause':
        if state in TERMINAL or state == S.PAUSED:
            raise InvalidTransition(state, action)
        return S.PAUSED
    if action == 'resume':
        if state != S.PAUSED:
            raise InvalidTransition(state, action)
        return paused_from or S.AWAITING_APPROVAL
    if action == 'cancel':
        if state in TERMINAL:
            raise InvalidTransition(state, action)
        return S.CANCELLED
    target = TRANSITIONS.get(action, {}).get(state)
    if target is None:
        raise InvalidTransition(state, action)
    return target


def can(state: S, action: str) -> bool:
    try:
        next_state(state, action)
        return True
    except InvalidTransition:
        return False


# Actions the citizen can take from each state (what the UI should offer).
_USER_ACTIONS: dict[S, list[str]] = {
    S.NEEDS_INFORMATION: ['clarify', 'upload_evidence'],
    S.AWAITING_APPROVAL: ['approve'],
    S.READY_TO_SUBMIT: ['submit'],
    S.AWAITING_USER_VERIFICATION: ['confirm', 'reject', 'upload_evidence'],
    S.FOLLOW_UP_REQUIRED: ['request_reopen'],
    S.REOPEN_REQUESTED: ['submit_reopen'],
    S.PAUSED: ['resume'],
}


def user_actions(state: S) -> list[str]:
    actions = list(_USER_ACTIONS.get(state, []))
    if can(state, 'pause'):
        actions.append('pause')
    if can(state, 'cancel'):
        actions.append('cancel')
    return actions
