from typing import Any, Literal

from pydantic import BaseModel, Field

from .workflow.states import State

Category = Literal['streetlight', 'pothole', 'garbage', 'water_leak', 'drainage', 'other']


class Location(BaseModel):
    address: str | None = None
    landmark: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    confirmed: bool = False

    @property
    def is_known(self) -> bool:
        return bool(self.landmark or self.address or (self.latitude is not None and self.longitude is not None))


class CompiledIntent(BaseModel):
    intent_type: str = 'civic_issue_resolution'
    title: str
    description: str
    category: str = 'streetlight'
    severity: str = 'medium'
    department: str = 'Municipal Corporation'
    sla_hours: int = 72
    location: Location = Field(default_factory=Location)
    duration: str | None = None
    desired_outcome: str
    evidence_requirements: list[str] = Field(default_factory=list)
    execution_steps: list[str] = Field(default_factory=list)
    success_conditions: list[str] = Field(default_factory=list)
    follow_up_policy: dict[str, Any] = Field(default_factory=lambda: {'enabled': True, 'requires_user_approval': True})
    confidence: float = 0
    missing_information: list[str] = Field(default_factory=list)
    compiled_by: str = 'rules'


class CompileRequest(BaseModel):
    transcript: str = Field(min_length=3)


class IntentCreate(BaseModel):
    transcript: str
    structured_intent: CompiledIntent


class ClarifyRequest(BaseModel):
    address: str | None = None
    landmark: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class EvidenceOut(BaseModel):
    id: str
    evidence_type: str
    file_name: str | None
    content_type: str | None
    source: str
    captured_at: str
    url: str
    sha256: str | None = None
    size: int | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class ProofCheckOut(BaseModel):
    id: int
    created_at: str
    verdict: str
    confidence: float
    observations: list[str]
    reasons: list[str]
    recommended_action: str
    provider: str
    evidence_ids: list[str]


class TimelineEventOut(BaseModel):
    event_type: str
    previous_state: str | None
    new_state: str
    payload: dict[str, Any]
    source: str
    created_at: str


class IntentOut(BaseModel):
    id: str
    title: str
    transcript: str
    structured_intent: CompiledIntent
    state: State
    paused_from: State | None = None
    complaint_reference: str | None = None
    evidence: list[EvidenceOut] = Field(default_factory=list)
    timeline: list[TimelineEventOut] = Field(default_factory=list)
    verification: dict[str, Any] | None = None
    proof_checks: list[ProofCheckOut] = Field(default_factory=list)
    documents: dict[str, str] = Field(default_factory=dict)
    sla_due_at: str | None = None
    escalated: bool = False
    available_actions: list[str] = Field(default_factory=list)
    authority_events: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str
