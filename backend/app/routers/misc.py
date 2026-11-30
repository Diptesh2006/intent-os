import asyncio
import json

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select

from ..models import EvidenceRow
from ..seed import scenarios
from ..services import clock, llm, storage
from ..services.events import broker
from ..workflow import service
from .deps import DB, Config

router = APIRouter(prefix='/api')

AUDIO_TYPES = {'audio/webm', 'audio/wav', 'audio/x-wav', 'audio/mpeg', 'audio/mp4', 'audio/ogg', 'audio/flac'}


@router.get('/health', tags=['system'])
def health(settings: Config):
    return {'status': 'ok', 'mode': 'demo' if settings.demo_mode else 'live'}


@router.get('/provider-status', tags=['system'])
def provider_status(settings: Config):
    on = settings.llm_enabled
    return {
        'ai_provider': 'nrouter' if on else 'offline',
        'configured': on,
        'model': settings.nrouter_model if on else None,
        'vision_model': settings.nrouter_vision_model if on else None,
        'transcription': on,
        'base_url': settings.nrouter_base_url if on else None,
        'authority': 'simulated',
        'demo_mode': settings.demo_mode,
        'profile_name': settings.profile_name,
        'city': settings.city,
        'clock_offset_hours': clock.offset_hours(),
        'now': clock.iso(),
    }


@router.post('/voice/transcribe', tags=['voice'])
def transcribe(settings: Config, file: UploadFile = File(...), language: str | None = None):
    content_type = (file.content_type or '').split(';')[0]
    if content_type not in AUDIO_TYPES:
        raise HTTPException(415, 'Unsupported audio type')
    data = file.file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(413, 'Audio exceeds 25 MB limit')
    if not settings.llm_enabled:
        raise HTTPException(503, 'Live transcription is not configured')
    try:
        text = llm.transcribe(settings, data, file.filename or 'recording.webm', content_type, language)
    except llm.LLMUnavailable as exc:
        raise HTTPException(502, 'Transcription provider failed') from exc
    return {'text': text, 'provider': 'nrouter', 'model': settings.nrouter_transcription_model}


@router.get('/evidence/{evidence_id}/file', tags=['evidence'])
def evidence_file(evidence_id: str, db: DB):
    ev = db.scalar(select(EvidenceRow).where(EvidenceRow.id == evidence_id))
    path = storage.resolve(ev.storage_path) if ev else None
    if path is None:
        raise HTTPException(404, 'Evidence file not found')
    return FileResponse(path, media_type=ev.content_type or 'application/octet-stream',
                        headers={'Cache-Control': 'public, max-age=86400'})


@router.get('/stream', tags=['system'])
async def stream(request: Request):
    """Server-Sent Events: one message per timeline event, plus a heartbeat."""
    queue = broker.subscribe()

    async def events():
        try:
            yield 'retry: 2000\n\n'
            while not await request.is_disconnected():
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f'data: {json.dumps(message)}\n\n'
                except asyncio.TimeoutError:
                    yield ': heartbeat\n\n'
        finally:
            broker.unsubscribe(queue)

    return StreamingResponse(events(), media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


# ----------------------------------------------------------------------------- demo director

demo = APIRouter(prefix='/api/demo', tags=['demo'])


def _require_demo(settings) -> None:
    if not settings.demo_mode:
        raise HTTPException(403, 'Demo controls are disabled')


@demo.post('/authority-events')
def authority_event(db: DB, settings: Config, i: str | None = None, intent_id: str | None = None,
                    event_name: str = 'false_resolution'):
    _require_demo(settings)
    target = i or intent_id
    if not target:
        raise HTTPException(422, 'intent id is required')
    row = service.get(db, target)
    service.authority_event(db, settings, row, event_name)
    db.commit()
    db.refresh(row)
    return service.to_out(row)


@demo.post('/fast-forward')
def fast_forward(db: DB, settings: Config, hours: float = 24):
    _require_demo(settings)
    if not 0 < hours <= 24 * 30:
        raise HTTPException(422, 'hours must be between 0 and 720')
    escalated = service.fast_forward(db, settings, hours)
    db.commit()
    broker.publish({'type': 'clock.advanced', 'offset_hours': clock.offset_hours()})
    return {'clock_offset_hours': clock.offset_hours(), 'now': clock.iso(), 'escalated': escalated}


@demo.post('/reset')
def reset(db: DB, settings: Config):
    _require_demo(settings)
    scenarios.reset(db, settings)
    broker.publish({'type': 'demo.reset'})
    return service.to_out(service.get(db, scenarios.HERO_ID))
