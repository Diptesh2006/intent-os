"""Use cases for an intention. Routers and demo seeding both go through these functions;
all state changes go through workflow.machine."""
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import EvidenceRow, IntentRow, ProofCheckRow, TimelineEventRow
from ..schemas import (ClarifyRequest, CompiledIntent, EvidenceOut, IntentOut, ProofCheckOut,
                       TimelineEventOut)
from ..services import authority_sim, clock, drafting, storage, verifier
from . import machine
from .states import State


class NotFound(Exception):
    pass


# --------------------------------------------------------------------------- helpers

def get(db: Session, intent_id: str) -> IntentRow:
    row = db.get(IntentRow, intent_id)
    if row is None:
        raise NotFound(intent_id)
    return row


def list_all(db: Session) -> list[IntentRow]:
    return list(db.scalars(select(IntentRow).order_by(IntentRow.created_at.desc())))


def compiled(row: IntentRow) -> CompiledIntent:
    return CompiledIntent.model_validate(row.structured_intent)


def record(db: Session, row: IntentRow, event_type: str, new_state: State | None = None,
           payload: dict | None = None, source: str = 'system') -> None:
    previous = row.state
    if new_state is not None:
        row.state = new_state.value
    row.updated_at = clock.iso()
    row.timeline.append(TimelineEventRow(
        event_type=event_type, previous_state=previous, new_state=row.state,
        payload=payload or {}, source=source, created_at=row.updated_at,
    ))
    db.info.setdefault('pending_events', []).append(
        {'type': 'intent.updated', 'intent_id': row.id, 'event_type': event_type, 'state': row.state}
    )


def act(db: Session, row: IntentRow, action: str, event_type: str, payload: dict | None = None,
        source: str = 'user') -> None:
    target = machine.next_state(State(row.state), action, State(row.paused_from) if row.paused_from else None)
    record(db, row, event_type, target, payload, source)


def set_document(row: IntentRow, key: str, text: str) -> None:
    row.documents = {**(row.documents or {}), key: text}


def add_evidence(db: Session, row: IntentRow, *, evidence_type: str, source: str, file_name: str | None,
                 content_type: str | None, storage_path: str | None, data: bytes | None,
                 meta: dict | None = None, evidence_id: str | None = None) -> EvidenceRow:
    ev = EvidenceRow(
        id=evidence_id or str(uuid4()), evidence_type=evidence_type, file_name=file_name, content_type=content_type,
        source=source, captured_at=clock.iso(), storage_path=storage_path,
        sha256=storage.sha256(data) if data else None, size=len(data) if data else None,
        meta={**(storage.image_metadata(data) if data and content_type in storage.IMAGE_TYPES else {}), **(meta or {})},
    )
    row.evidence.append(ev)
    return ev


def add_asset_evidence(db: Session, row: IntentRow, asset: str, evidence_type: str, source: str) -> EvidenceRow:
    path = storage.ASSET_PREFIX + asset
    return add_evidence(db, row, evidence_type=evidence_type, source=source, file_name=asset,
                        content_type='image/png', storage_path=path, data=storage.read(path), meta={'asset': asset})


def _missing(intent: CompiledIntent, row: IntentRow | None) -> list[str]:
    has_photo = row is not None and any(e.evidence_type == 'initial_photograph' for e in row.evidence)
    missing = [] if intent.location.is_known else ['location']
    if 'initial_photograph' in intent.missing_information and not has_photo:
        missing.append('initial_photograph')
    return missing


def _refresh_missing(db: Session, row: IntentRow) -> None:
    intent = compiled(row)
    intent.missing_information = _missing(intent, row)
    row.structured_intent = intent.model_dump(mode='json')
    if not intent.missing_information and row.state == State.NEEDS_INFORMATION.value:
        act(db, row, 'clarify_complete', 'INFORMATION_COMPLETE', {'note': 'All required information provided'})


# --------------------------------------------------------------------------- serialisation

def to_out(row: IntentRow) -> IntentOut:
    state = State(row.state)
    return IntentOut(
        id=row.id, title=row.title, transcript=row.transcript, structured_intent=compiled(row), state=state,
        paused_from=State(row.paused_from) if row.paused_from else None,
        complaint_reference=row.complaint_reference,
        evidence=[EvidenceOut(
            id=e.id, evidence_type=e.evidence_type, file_name=e.file_name, content_type=e.content_type,
            source=e.source, captured_at=e.captured_at, url=f'/api/evidence/{e.id}/file',
            sha256=e.sha256, size=e.size, meta=e.meta or {},
        ) for e in row.evidence],
        timeline=[TimelineEventOut(
            event_type=t.event_type, previous_state=t.previous_state, new_state=t.new_state,
            payload=t.payload or {}, source=t.source, created_at=t.created_at,
        ) for t in row.timeline],
        verification=row.verification,
        proof_checks=[ProofCheckOut(
            id=p.id, created_at=p.created_at, verdict=p.verdict, confidence=p.confidence,
            observations=p.observations or [], reasons=p.reasons or [],
            recommended_action=p.recommended_action, provider=p.provider, evidence_ids=p.evidence_ids or [],
        ) for p in row.proof_checks],
        documents=row.documents or {}, sla_due_at=row.sla_due_at, escalated=row.escalated,
        available_actions=machine.user_actions(state),
        authority_events=authority_sim.available_events(state),
        created_at=row.created_at, updated_at=row.updated_at,
    )


# --------------------------------------------------------------------------- use cases

def create(db: Session, settings: Settings, transcript: str, intent: CompiledIntent,
           intent_id: str | None = None) -> IntentRow:
    intent = intent.model_copy(deep=True)
    intent.missing_information = _missing(intent, None)
    ts = clock.iso()
    row = IntentRow(
        id=intent_id or str(uuid4()), title=intent.title, transcript=transcript,
        structured_intent=intent.model_dump(mode='json'),
        state=(State.NEEDS_INFORMATION if intent.missing_information else State.AWAITING_APPROVAL).value,
        documents={'complaint': drafting.complaint(settings, intent, transcript)},
        escalated=False, created_at=ts, updated_at=ts,
    )
    db.add(row)
    record(db, row, 'INTENT_CREATED', payload={'missing_information': intent.missing_information,
                                                 'compiled_by': intent.compiled_by}, source='user')
    return row


def clarify(db: Session, settings: Settings, row: IntentRow, body: ClarifyRequest) -> None:
    if State(row.state) != State.NEEDS_INFORMATION:
        raise machine.InvalidTransition(State(row.state), 'clarify')
    intent = compiled(row)
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(intent.location, key, value)
    intent.location.confirmed = intent.location.is_known
    row.structured_intent = intent.model_dump(mode='json')
    set_document(row, 'complaint', drafting.complaint(settings, intent, row.transcript))
    record(db, row, 'INFORMATION_ADDED', payload={'location': intent.location.model_dump(exclude_none=True)},
           source='user')
    _refresh_missing(db, row)


def approve(db: Session, row: IntentRow) -> None:
    act(db, row, 'approve', 'WORKFLOW_APPROVED', {'note': 'Citizen approved the plan and complaint draft'})


def execute(db: Session, row: IntentRow) -> None:
    state = State(row.state)
    if state == State.READY_TO_SUBMIT:
        row.complaint_reference = f'PL-{clock.now():%y%m%d}-{uuid4().hex[:6].upper()}'
        act(db, row, 'submit', 'COMPLAINT_SUBMITTED', {'reference': row.complaint_reference,
                                                         'note': f'Filed with {compiled(row).department}'}, 'proofloop')
        _acknowledge(db, row, 'COMPLAINT_ACKNOWLEDGED')
    elif state == State.REOPEN_REQUESTED:
        act(db, row, 'reopen_accepted', 'REOPEN_ACCEPTED', {'reference': row.complaint_reference,
                                                             'note': 'Authority reopened the complaint'}, 'demo-authority')
        row.sla_due_at = clock.iso(clock.now() + timedelta(hours=compiled(row).sla_hours))
        row.escalated = False
    else:
        raise machine.InvalidTransition(state, 'execute')


def _acknowledge(db: Session, row: IntentRow, event_type: str) -> None:
    hours = compiled(row).sla_hours
    row.sla_due_at = clock.iso(clock.now() + timedelta(hours=hours))
    act(db, row, 'acknowledge', event_type,
        {'reference': row.complaint_reference, 'note': f'Acknowledged · resolution due within {hours} h'},
        'demo-authority')


def authority_event(db: Session, settings: Settings, row: IntentRow, event_name: str) -> None:
    spec = authority_sim.EVENTS.get(event_name)
    state = State(row.state)
    if spec is None or state not in spec['from']:
        raise machine.InvalidTransition(state, f'authority:{event_name}')
    if event_name == 'assign':
        act(db, row, 'assign', spec['event_type'], {'note': spec['note']}, 'demo-authority')
        return
    asset = authority_sim.resolution_photo(compiled(row).category, event_name)
    ev = add_asset_evidence(db, row, asset, 'authority_resolution_photo', 'authority')
    act(db, row, 'authority_resolve', spec['event_type'],
        {'note': spec['note'], 'evidence_id': ev.id, 'authority_status': 'RESOLVED'}, 'demo-authority')
    run_proof_check(db, settings, row)


def run_proof_check(db: Session, settings: Settings, row: IntentRow) -> ProofCheckRow | None:
    intent = compiled(row)
    before = next((e for e in row.evidence if e.evidence_type == 'initial_photograph'), None)
    resolution = next((e for e in reversed(row.evidence) if e.source == 'authority'), None)
    if resolution is None:
        return None
    # row.evidence is in upload order, so a citizen photo after the resolution photo is a follow-up.
    later = row.evidence[row.evidence.index(resolution) + 1:]
    after = next((e for e in reversed(later) if e.source == 'user' and e.content_type in storage.IMAGE_TYPES), None)
    photos = []
    for role, ev in (('before', before), ('resolution', resolution), ('after', after)):
        if ev is not None and (data := storage.read(ev.storage_path)):
            photos.append(verifier.Photo(role, ev.id, data, (ev.meta or {}).get('asset')))
    result = verifier.check(settings, intent.category, intent.desired_outcome, photos)
    check = ProofCheckRow(
        created_at=clock.iso(), verdict=result.verdict, confidence=result.confidence,
        observations=result.observations, reasons=result.reasons,
        recommended_action=result.recommended_action, provider=result.provider, evidence_ids=result.evidence_ids,
    )
    row.proof_checks.append(check)
    record(db, row, 'PROOF_CHECK_COMPLETED', payload={
        'verdict': result.verdict, 'confidence': result.confidence,
        'reason': (result.observations or result.reasons or [''])[0], 'provider': result.provider,
    }, source='verification-engine')
    return check


def latest_check(row: IntentRow) -> ProofCheckRow | None:
    return max(row.proof_checks, key=lambda p: (p.created_at, p.id or 0), default=None)


def verify(db: Session, row: IntentRow, confirmed: bool) -> None:
    check = latest_check(row)
    ai = {'ai_verdict': check.verdict, 'ai_confidence': check.confidence, 'ai_observations': check.observations} if check else {}
    if confirmed:
        row.verification = {
            'result': 'VERIFIED', 'authority_status': 'RESOLVED', 'user_confirmation': 'CONFIRMED',
            'evidence_status': 'SUFFICIENT' if not check or check.verdict == 'VERIFIED' else 'DISPUTED',
            'reason': 'Citizen confirmed the outcome on site', 'recommended_action': 'CLOSE', **ai,
        }
        act(db, row, 'confirm', 'OUTCOME_VERIFIED', row.verification)
    else:
        reason = (check.observations[0] if check and check.verdict != 'VERIFIED' and check.observations
                  else 'Citizen reports the issue is still present')
        row.verification = {
            'result': 'UNVERIFIED', 'authority_status': 'RESOLVED', 'user_confirmation': 'REJECTED',
            'evidence_status': 'INSUFFICIENT', 'reason': reason, 'recommended_action': 'REQUEST_REOPENING', **ai,
        }
        act(db, row, 'reject', 'VERIFICATION_FAILED', row.verification, 'verification-engine')


def follow_up(db: Session, settings: Settings, row: IntentRow) -> None:
    resolved = next((t for t in row.timeline if t.event_type.startswith('AUTHORITY_MARKED')), None)
    check = latest_check(row)
    observations = check.observations if check and check.verdict != 'VERIFIED' else []
    set_document(row, 'reopening', drafting.reopening(
        settings, compiled(row), row.complaint_reference, resolved.created_at if resolved else None, observations))
    act(db, row, 'request_reopen', 'REOPENING_APPROVED',
        {'reason': 'Official resolution conflicted with the evidence'})


def pause(db: Session, row: IntentRow) -> None:
    previous = row.state
    act(db, row, 'pause', 'INTENT_PAUSED')
    row.paused_from = previous


def resume(db: Session, row: IntentRow) -> None:
    act(db, row, 'resume', 'INTENT_RESUMED')
    row.paused_from = None


def cancel(db: Session, row: IntentRow) -> None:
    act(db, row, 'cancel', 'INTENT_CANCELLED')


def upload_evidence(db: Session, settings: Settings, row: IntentRow, *, data: bytes, file_name: str | None,
                    content_type: str, evidence_type: str) -> EvidenceRow:
    if State(row.state) in machine.TERMINAL:
        raise machine.InvalidTransition(State(row.state), 'upload_evidence')
    evidence_id = str(uuid4())
    path = storage.save_upload(settings, evidence_id, data, content_type)
    ev = add_evidence(db, row, evidence_type=evidence_type, source='user', file_name=file_name,
                      content_type=content_type, storage_path=path, data=data, evidence_id=evidence_id)
    record(db, row, 'EVIDENCE_UPLOADED', payload={'evidence_id': ev.id, 'evidence_type': evidence_type,
                                                    'file_name': file_name}, source='user')
    state = State(row.state)
    if state == State.NEEDS_INFORMATION:
        _refresh_missing(db, row)
    elif state == State.AWAITING_USER_VERIFICATION and content_type in storage.IMAGE_TYPES:
        run_proof_check(db, settings, row)
    return ev


def fast_forward(db: Session, settings: Settings, hours: float) -> list[str]:
    clock.advance(hours)
    escalated = []
    for row in list_all(db):
        if (row.sla_due_at and not row.escalated
                and State(row.state) in (State.ACKNOWLEDGED, State.IN_PROGRESS)
                and clock.parse(row.sla_due_at) < clock.now()):
            row.escalated = True
            set_document(row, 'escalation', drafting.escalation(settings, compiled(row), row.complaint_reference, row.sla_due_at))
            record(db, row, 'SLA_BREACHED', payload={
                'note': f'No resolution within {compiled(row).sla_hours} h. Escalated to the zonal commissioner',
                'due_at': row.sla_due_at,
            }, source='proofloop')
            escalated.append(row.id)
    return escalated
