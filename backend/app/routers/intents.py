from collections.abc import Callable

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..schemas import ClarifyRequest, CompiledIntent, CompileRequest, IntentCreate, IntentOut
from ..services import compiler, storage
from ..workflow import service
from .deps import DB, Config

router = APIRouter(prefix='/api/intents', tags=['intents'])


def _commit(db, row) -> IntentOut:
    db.commit()
    db.refresh(row)
    return service.to_out(row)


def _run(db, intent_id: str, fn: Callable) -> IntentOut:
    row = service.get(db, intent_id)
    fn(row)
    return _commit(db, row)


@router.post('/compile', response_model=CompiledIntent)
def compile_intent(body: CompileRequest, settings: Config):
    return compiler.compile_intent(settings, body.transcript)


@router.post('', response_model=IntentOut)
def create(body: IntentCreate, db: DB, settings: Config):
    row = service.create(db, settings, body.transcript, body.structured_intent)
    return _commit(db, row)


@router.get('', response_model=list[IntentOut])
def list_all(db: DB):
    return [service.to_out(r) for r in service.list_all(db)]


@router.get('/{intent_id}', response_model=IntentOut)
def detail(intent_id: str, db: DB):
    return service.to_out(service.get(db, intent_id))


@router.post('/{intent_id}/clarify', response_model=IntentOut)
def clarify(intent_id: str, body: ClarifyRequest, db: DB, settings: Config):
    return _run(db, intent_id, lambda row: service.clarify(db, settings, row, body))


@router.post('/{intent_id}/approve', response_model=IntentOut)
def approve(intent_id: str, db: DB):
    return _run(db, intent_id, lambda row: service.approve(db, row))


@router.post('/{intent_id}/execute', response_model=IntentOut)
def execute(intent_id: str, db: DB):
    return _run(db, intent_id, lambda row: service.execute(db, row))


@router.post('/{intent_id}/verify', response_model=IntentOut)
def verify(intent_id: str, db: DB, confirmed: bool = False):
    return _run(db, intent_id, lambda row: service.verify(db, row, confirmed))


@router.post('/{intent_id}/follow-up', response_model=IntentOut)
def follow_up(intent_id: str, db: DB, settings: Config):
    return _run(db, intent_id, lambda row: service.follow_up(db, settings, row))


@router.post('/{intent_id}/proof-check', response_model=IntentOut)
def proof_check(intent_id: str, db: DB, settings: Config):
    def run(row):
        if service.run_proof_check(db, settings, row) is None:
            raise HTTPException(409, 'There is no authority resolution to check yet')
    return _run(db, intent_id, run)


@router.post('/{intent_id}/pause', response_model=IntentOut)
def pause(intent_id: str, db: DB):
    return _run(db, intent_id, lambda row: service.pause(db, row))


@router.post('/{intent_id}/resume', response_model=IntentOut)
def resume(intent_id: str, db: DB):
    return _run(db, intent_id, lambda row: service.resume(db, row))


@router.post('/{intent_id}/cancel', response_model=IntentOut)
def cancel(intent_id: str, db: DB):
    return _run(db, intent_id, lambda row: service.cancel(db, row))


@router.post('/{intent_id}/evidence', response_model=IntentOut)
def evidence(intent_id: str, db: DB, settings: Config, file: UploadFile = File(...),
             evidence_type: str = 'follow_up_photograph'):
    # Sync handler on purpose: it may run a slow vision check, which must not block the event loop.
    if file.content_type not in storage.EVIDENCE_TYPES:
        raise HTTPException(415, 'Unsupported evidence type')
    data = file.file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f'Evidence exceeds {settings.max_upload_mb} MB limit')
    if not data:
        raise HTTPException(422, 'Empty file')
    return _run(db, intent_id, lambda row: service.upload_evidence(
        db, settings, row, data=data, file_name=file.filename, content_type=file.content_type,
        evidence_type=evidence_type))
