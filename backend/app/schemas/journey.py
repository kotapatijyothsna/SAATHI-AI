"""Pydantic schemas for the Care Journey Orchestrator."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

JourneyType = Literal["appointment", "refill"]
StepAction = Literal[
    "approve",
    "reject",
    "submit",
    "simulate_provider_confirm",
    "simulate_provider_fail",
    "offer",
    "accept",
    "decline",
    "complete",
    "fail",
    "skip",
    "retry",
]


class JourneyUnderstandRequest(BaseModel):
    request_text: str = Field(..., min_length=3, max_length=1000)
    language: Optional[Literal["en", "te"]] = None


class JourneyIntentOut(BaseModel):
    """Read-back of what SAATHI understood. Nothing is saved until the user confirms it."""

    journey_type: Optional[JourneyType] = None
    appointment_at: Optional[datetime] = None
    appointment_date: Optional[str] = None
    appointment_time: Optional[str] = None
    location_name: Optional[str] = None
    purpose: Optional[str] = None
    needs_transport: bool = False
    needs_companion: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    readback: str = ""
    extraction_source: Literal["llm", "rules"] = "rules"
    validation_notes: list[str] = Field(default_factory=list)


class JourneyCreate(BaseModel):
    request_text: str = Field(..., min_length=3, max_length=1000)
    journey_type: JourneyType = "appointment"
    appointment_at: Optional[datetime] = None
    location_name: Optional[str] = Field(default=None, max_length=200)
    purpose: Optional[str] = Field(default=None, max_length=200)
    needs_transport: bool = False
    needs_companion: bool = False
    extraction_source: Literal["llm", "rules", "user"] = "user"
    idempotency_key: Optional[str] = Field(default=None, max_length=80)


class StepActionRequest(BaseModel):
    action: StepAction
    note: Optional[str] = Field(default=None, max_length=500)
    family_member_id: Optional[int] = None


class RescheduleRequest(BaseModel):
    new_appointment_at: datetime
    reason: Optional[str] = Field(default=None, max_length=300)


class ProposalDecision(BaseModel):
    decision: Literal["apply", "reject"]


class JourneyStepOut(BaseModel):
    id: int
    step_key: str
    step_type: str
    title: str
    detail: Optional[str] = None
    order_index: int
    depends_on: list[str]
    blocked_by: list[str]
    status: str
    requires_approval: bool
    uses_provider: bool
    is_simulated: bool
    due_at: Optional[datetime] = None
    owner_member_id: Optional[int] = None
    owner_name: Optional[str] = None
    owner_status: str
    offer_expires_at: Optional[datetime] = None
    provider_name: Optional[str] = None
    provider_reference: Optional[str] = None
    estimated_cost: Optional[str] = None
    cancellation_policy: Optional[str] = None
    verified_by: Optional[str] = None
    verification_note: Optional[str] = None
    failure_reason: Optional[str] = None
    needs_reconfirmation: bool
    allowed_actions: list[str]
    waiting_on: Optional[str] = None
    exception_options: list[str] = Field(default_factory=list)


class JourneyProposalOut(BaseModel):
    id: int
    change_type: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    impacts: list[dict[str, Any]]
    status: str
    proposed_by: Optional[str] = None
    decided_by: Optional[str] = None
    created_at: datetime
    decided_at: Optional[datetime] = None


class JourneyOut(BaseModel):
    id: int
    user_id: int
    title: str
    journey_type: str
    request_text: str
    status: str
    appointment_at: Optional[datetime] = None
    location_name: Optional[str] = None
    purpose: Optional[str] = None
    needs_transport: bool
    needs_companion: bool
    extraction_source: str
    reminder_id: Optional[int] = None
    progress: dict[str, int]
    next_action: Optional[str] = None
    steps: list[JourneyStepOut]
    proposals: list[JourneyProposalOut]
    created_at: datetime
    updated_at: datetime


class CandidateOut(BaseModel):
    family_member_id: int
    name: str
    relationship_label: Optional[str] = None
    score: int
    active_load: int
    reasons: list[str]


class WorkloadOut(BaseModel):
    family_member_id: int
    name: str
    relationship_label: Optional[str] = None
    availability_preferences: Optional[str] = None
    offered: int
    accepted: int
    completed: int
    declined: int
