from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class IntentRow(Base):
    __tablename__ = 'intents'

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    transcript: Mapped[str] = mapped_column(Text)
    structured_intent: Mapped[dict[str, Any]] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(40), index=True)
    paused_from: Mapped[str | None] = mapped_column(String(40), nullable=True)
    complaint_reference: Mapped[str | None] = mapped_column(String(40), nullable=True)
    verification: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    documents: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    sla_due_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40))

    timeline: Mapped[list['TimelineEventRow']] = relationship(
        back_populates='intent', cascade='all, delete-orphan', order_by='TimelineEventRow.id.desc()'
    )
    evidence: Mapped[list['EvidenceRow']] = relationship(
        back_populates='intent', cascade='all, delete-orphan', order_by='EvidenceRow.seq'
    )
    proof_checks: Mapped[list['ProofCheckRow']] = relationship(
        back_populates='intent', cascade='all, delete-orphan', order_by='ProofCheckRow.id.desc()'
    )


class TimelineEventRow(Base):
    __tablename__ = 'timeline_events'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    intent_id: Mapped[str] = mapped_column(ForeignKey('intents.id', ondelete='CASCADE'), index=True)
    event_type: Mapped[str] = mapped_column(String(60))
    previous_state: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_state: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[str] = mapped_column(String(40))

    intent: Mapped[IntentRow] = relationship(back_populates='timeline')


class EvidenceRow(Base):
    __tablename__ = 'evidence'

    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    intent_id: Mapped[str] = mapped_column(ForeignKey('intents.id', ondelete='CASCADE'), index=True)
    evidence_type: Mapped[str] = mapped_column(String(60))
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str] = mapped_column(String(40))
    captured_at: Mapped[str] = mapped_column(String(40))
    # Either an absolute/relative file path in UPLOAD_DIR, or "asset:<name>" for bundled demo images.
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    intent: Mapped[IntentRow] = relationship(back_populates='evidence')


class ProofCheckRow(Base):
    __tablename__ = 'proof_checks'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    intent_id: Mapped[str] = mapped_column(ForeignKey('intents.id', ondelete='CASCADE'), index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    verdict: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[float] = mapped_column(Float)
    observations: Mapped[list[str]] = mapped_column(JSON, default=list)
    reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    recommended_action: Mapped[str] = mapped_column(String(40))
    provider: Mapped[str] = mapped_column(String(60))
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)

    intent: Mapped[IntentRow] = relationship(back_populates='proof_checks')
