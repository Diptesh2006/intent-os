"""Demo scenarios. Each one is built by driving the real workflow under a backdated clock,
so its timeline, documents and proof checks are exactly what the live app would produce."""
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import EvidenceRow, IntentRow, ProofCheckRow, TimelineEventRow
from ..schemas import Location
from ..services import clock, compiler
from ..workflow import service

HERO_ID = 'demo-streetlight'
HERO_TRANSCRIPT = ('There is a streetlight near my house on 12th Main that has not been working for five days. '
                   'Please report it and keep following up until it is actually repaired. Photo attached.')


def _at(days_ago: float) -> None:
    clock.set_offset(timedelta(days=-days_ago))


def _new(db: Session, settings: Settings, intent_id: str, transcript: str, landmark: str,
         lat: float, lon: float, photo: str):
    intent = compiler.compile_rules(transcript)
    intent.location = Location(landmark=landmark, latitude=lat, longitude=lon, confirmed=True)
    intent.missing_information = []
    row = service.create(db, settings, transcript, intent, intent_id=intent_id)
    service.add_asset_evidence(db, row, photo, 'initial_photograph', 'user')
    return row


def seed(db: Session, settings: Settings) -> None:
    # Seeds always use the offline engines so the starting state is identical on every reset.
    settings = settings.model_copy(update={'nrouter_api_key': None})
    try:
        # (b) Pothole: the full loop, already verified.
        _at(14)
        pothole = _new(db, settings, 'demo-pothole',
                       'Big pothole opposite the Indiranagar metro station, it has been there for two weeks. Photo attached.',
                       'Opposite Indiranagar metro station', 12.97838, 77.63847, 'pothole-before.png')
        service.approve(db, pothole)
        _at(13.9)
        service.execute(db, pothole)
        _at(9)
        service.authority_event(db, settings, pothole, 'assign')
        _at(7.5)
        service.authority_event(db, settings, pothole, 'final_repair')
        _at(7.2)
        service.verify(db, pothole, confirmed=True)

        # (c) Garbage: authority claimed it was cleared; the proof check disagrees.
        _at(6)
        garbage = _new(db, settings, 'demo-garbage',
                       'Garbage has been dumped outside the park gate on 80 Feet Road for a week. Picture attached.',
                       'Outside the park gate, 80 Feet Road', 12.97183, 77.64112, 'garbage-before.png')
        service.approve(db, garbage)
        _at(5.9)
        service.execute(db, garbage)
        _at(3)
        service.authority_event(db, settings, garbage, 'false_resolution')
        _at(2.6)
        service.verify(db, garbage, confirmed=False)

        # (d) Water leak: just reported, still needs a photo.
        _at(0.1)
        leak = compiler.compile_rules('A water pipe is leaking near the bus stop on CMH Road since three days.')
        leak.location = Location(landmark='Near the bus stop, CMH Road', latitude=12.97864, longitude=77.64521,
                                 confirmed=True)
        service.create(db, settings, 'A water pipe is leaking near the bus stop on CMH Road since three days.',
                       leak, intent_id='demo-water-leak')

        # (a) Hero streetlight: ready for the live walkthrough.
        _at(0)
        _new(db, settings, HERO_ID, HERO_TRANSCRIPT, 'Near my house, 12th Main, HAL 2nd Stage',
             12.96921, 77.64093, 'streetlight-before.png')
        db.commit()
    finally:
        clock.set_offset(timedelta(0))


def reset(db: Session, settings: Settings) -> None:
    for model in (TimelineEventRow, ProofCheckRow, EvidenceRow, IntentRow):
        db.execute(delete(model))
    db.commit()
    clock.set_offset(timedelta(0))
    seed(db, settings)
