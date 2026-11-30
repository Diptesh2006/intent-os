"""Simulated clock. The demo director can fast-forward time to show SLA breaches and escalation."""
from datetime import datetime, timedelta, timezone

_offset = timedelta(0)


def now() -> datetime:
    return datetime.now(timezone.utc) + _offset


def iso(dt: datetime | None = None) -> str:
    return (dt or now()).isoformat()


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value)


def advance(hours: float) -> None:
    global _offset
    _offset += timedelta(hours=hours)


def set_offset(delta: timedelta) -> None:
    global _offset
    _offset = delta


def offset_hours() -> float:
    return _offset.total_seconds() / 3600
