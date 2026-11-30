import pytest

from app.workflow import machine
from app.workflow.states import State

HERO = 'demo-streetlight'


def post(client, path, **kw):
    r = client.post(path, **kw)
    assert r.status_code == 200, r.text
    return r.json()


def test_seeded_scenarios(client):
    states = {x['id']: x['state'] for x in client.get('/api/intents').json()}
    assert states == {
        'demo-streetlight': 'AWAITING_APPROVAL',
        'demo-water-leak': 'NEEDS_INFORMATION',
        'demo-garbage': 'FOLLOW_UP_REQUIRED',
        'demo-pothole': 'VERIFIED_COMPLETE',
    }
    assert client.get('/api/intents').json()[0]['id'] == HERO
    garbage = client.get('/api/intents/demo-garbage').json()
    assert garbage['proof_checks'][0]['verdict'] == 'UNVERIFIED'


def test_golden_path_reaches_verified_complete(client):
    post(client, f'/api/intents/{HERO}/approve')
    x = post(client, f'/api/intents/{HERO}/execute')
    assert x['state'] == 'ACKNOWLEDGED' and x['complaint_reference'].startswith('PL-') and x['sla_due_at']

    x = post(client, f'/api/demo/authority-events?intent_id={HERO}&event_name=false_resolution')
    assert x['state'] == 'AWAITING_USER_VERIFICATION'
    assert x['proof_checks'][0]['verdict'] == 'UNVERIFIED'
    assert x['timeline'][0]['event_type'] == 'PROOF_CHECK_COMPLETED'
    assert any(e['source'] == 'authority' for e in x['evidence'])

    x = post(client, f'/api/intents/{HERO}/verify?confirmed=false')
    assert x['state'] == 'FOLLOW_UP_REQUIRED'
    assert 'underexposed' in x['verification']['reason']

    x = post(client, f'/api/intents/{HERO}/follow-up')
    assert x['state'] == 'REOPEN_REQUESTED' and x['complaint_reference'] in x['documents']['reopening']
    assert post(client, f'/api/intents/{HERO}/execute')['state'] == 'IN_PROGRESS'

    x = post(client, f'/api/demo/authority-events?i={HERO}&event_name=final_repair')
    assert x['proof_checks'][0]['verdict'] == 'VERIFIED'
    x = post(client, f'/api/intents/{HERO}/verify?confirmed=true')
    assert x['state'] == 'VERIFIED_COMPLETE'
    assert x['verification']['ai_verdict'] == 'VERIFIED'
    assert x['available_actions'] == []


def test_needs_information_flow(client, png_bytes):
    c = post(client, '/api/intents/compile', json={'transcript': 'Report a broken streetlight'})
    assert set(c['missing_information']) == {'location', 'initial_photograph'}
    x = post(client, '/api/intents', json={'transcript': 'Report a broken streetlight', 'structured_intent': c})
    assert x['state'] == 'NEEDS_INFORMATION'
    i = x['id']

    x = post(client, f'/api/intents/{i}/clarify', json={'landmark': 'Opposite the temple', 'latitude': 12.9, 'longitude': 77.6})
    assert x['state'] == 'NEEDS_INFORMATION'
    assert x['structured_intent']['missing_information'] == ['initial_photograph']

    x = post(client, f'/api/intents/{i}/evidence?evidence_type=initial_photograph',
             files={'file': ('before.png', png_bytes, 'image/png')})
    assert x['state'] == 'AWAITING_APPROVAL'
    assert x['structured_intent']['missing_information'] == []
    assert 'Opposite the temple' in x['documents']['complaint']


def test_pause_resume_restores_previous_state(client):
    post(client, f'/api/intents/{HERO}/approve')
    assert post(client, f'/api/intents/{HERO}/pause')['state'] == 'PAUSED'
    x = post(client, f'/api/intents/{HERO}/resume')
    assert x['state'] == 'READY_TO_SUBMIT' and x['paused_from'] is None


def test_invalid_actions_return_409(client):
    assert client.post(f'/api/intents/{HERO}/verify?confirmed=true').status_code == 409
    assert client.post(f'/api/intents/{HERO}/follow-up').status_code == 409
    assert client.post(f'/api/intents/{HERO}/resume').status_code == 409
    assert client.post(f'/api/demo/authority-events?i={HERO}&event_name=final_repair').status_code == 409
    assert client.post('/api/intents/demo-pothole/cancel').status_code == 409
    assert client.post('/api/intents/nope/approve').status_code == 404


def test_sla_breach_escalates(client):
    post(client, f'/api/intents/{HERO}/approve')
    post(client, f'/api/intents/{HERO}/execute')
    r = post(client, '/api/demo/fast-forward?hours=80')
    assert HERO in r['escalated']
    x = client.get(f'/api/intents/{HERO}').json()
    assert x['escalated'] and x['timeline'][0]['event_type'] == 'SLA_BREACHED'
    assert 'Zonal Commissioner' in x['documents']['escalation']
    assert post(client, '/api/demo/fast-forward?hours=10')['escalated'] == []


ALL_ACTIONS = list(machine.TRANSITIONS) + ['pause', 'resume', 'cancel']


@pytest.mark.parametrize('state', list(State))
@pytest.mark.parametrize('action', ALL_ACTIONS)
def test_transition_table(state, action):
    allowed = state in machine.TRANSITIONS.get(action, {})
    if action == 'pause':
        allowed = state not in machine.TERMINAL and state != State.PAUSED
    elif action == 'resume':
        allowed = state == State.PAUSED
    elif action == 'cancel':
        allowed = state not in machine.TERMINAL
    if allowed:
        assert isinstance(machine.next_state(state, action), State)
    else:
        with pytest.raises(machine.InvalidTransition):
            machine.next_state(state, action)


def test_user_actions_are_reachable():
    for state in State:
        for action in machine.user_actions(state):
            assert action in {'clarify', 'upload_evidence', 'approve', 'submit', 'confirm', 'reject',
                              'request_reopen', 'submit_reopen', 'resume', 'pause', 'cancel'}
