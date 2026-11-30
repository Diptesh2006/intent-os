from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base
from .services.events import broker


def make_engine(url: str) -> Engine:
    if url.startswith('sqlite'):
        if url in ('sqlite://', 'sqlite:///:memory:'):
            return create_engine(url, connect_args={'check_same_thread': False}, poolclass=StaticPool)
        db_path = url.split('sqlite:///', 1)[-1]
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(url, connect_args={'check_same_thread': False})
    return create_engine(url, pool_pre_ping=True)


def init_db(engine: Engine) -> sessionmaker[Session]:
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=True)


def get_db(request: Request) -> Iterator[Session]:
    session: Session = request.app.state.sessionmaker()
    try:
        yield session
    finally:
        session.close()


# Timeline events queue a message on the session; it is published only once the commit succeeds.
@event.listens_for(Session, 'after_commit')
def _publish_pending(session: Session) -> None:
    for message in session.info.pop('pending_events', []):
        broker.publish(message)


@event.listens_for(Session, 'after_rollback')
def _drop_pending(session: Session) -> None:
    session.info.pop('pending_events', None)
