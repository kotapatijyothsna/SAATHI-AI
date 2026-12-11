"""Pydantic schemas for Care Tasks, Appointment Checklists, Family Circle, Permissions, Messages & Audit Logs."""

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, EmailStr, Field

TaskType = Literal["appointment", "follow_up", "transport", "medication", "household", "general"]
CareTaskStatus = Literal[
    "proposed",
    "awaiting_approval",
    "accepted",
    "in_progress",
    "completed",
    "failed",
    "cancelled",
]
FamilyRole = Literal["view", "approve", "coordinate", "emergency_contact"]
DataScope = Literal["reminders", "medications", "checkins", "location", "tasks", "summaries"]
MessageType = Literal["message", "checkin_note", "false_alarm_report", "correction"]


class AppointmentChecklistData(BaseModel):
    documents: list[str] = Field(default_factory=list)
    transport: str = ""
    contact_details: str = ""
    clinician_questions: list[str] = Field(default_factory=list)
    checked_items: list[str] = Field(default_factory=list)


class CareTaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    task_type: TaskType = "appointment"
    due_at: Optional[datetime] = None
    follow_up_date: Optional[date] = None
    follow_up_notes: Optional[str] = Field(default=None, max_length=1000)
    location_name: Optional[str] = Field(default=None, max_length=200)
    location_address: Optional[str] = Field(default=None, max_length=500)
    checklist: Optional[AppointmentChecklistData] = None
    transport_provider: Optional[str] = Field(default=None, max_length=150)
    estimated_cost: Optional[str] = Field(default=None, max_length=100)
    cancellation_policy: Optional[str] = Field(default=None, max_length=255)
    requires_approval: bool = True
    assigned_member_id: Optional[int] = None
    create_follow_up_reminder: bool = False


class CareTaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    task_type: Optional[TaskType] = None
    due_at: Optional[datetime] = None
    follow_up_date: Optional[date] = None
    follow_up_notes: Optional[str] = Field(default=None, max_length=1000)
    location_name: Optional[str] = Field(default=None, max_length=200)
    location_address: Optional[str] = Field(default=None, max_length=500)
    checklist: Optional[AppointmentChecklistData] = None
    transport_provider: Optional[str] = Field(default=None, max_length=150)
    estimated_cost: Optional[str] = Field(default=None, max_length=100)
    cancellation_policy: Optional[str] = Field(default=None, max_length=255)
    requires_approval: Optional[bool] = None
    inaccuracy_note: Optional[str] = Field(default=None, max_length=1000)


class CareTaskStatusChange(BaseModel):
    status: CareTaskStatus
    reason: Optional[str] = Field(default=None, max_length=500)


class CareTaskAssignRequest(BaseModel):
    family_member_id: int


class CareTaskMemberDecision(BaseModel):
    decision: Literal["accept", "decline"]
    reason: Optional[str] = Field(default=None, max_length=500)


class CareTaskApprovalRequest(BaseModel):
    decision: Literal["approve", "reject"]
    reason: Optional[str] = Field(default=None, max_length=500)


class CareTaskOut(BaseModel):
    id: int
    user_id: int
    title: str
    description: Optional[str] = None
    task_type: str
    status: str
    due_at: Optional[datetime] = None
    follow_up_date: Optional[date] = None
    follow_up_notes: Optional[str] = None
    location_name: Optional[str] = None
    location_address: Optional[str] = None
    checklist: AppointmentChecklistData = Field(default_factory=AppointmentChecklistData)
    transport_provider: Optional[str] = None
    estimated_cost: Optional[str] = None
    cancellation_policy: Optional[str] = None
    booking_status: str = "none"
    requires_approval: bool
    approval_state: str
    assigned_member_id: Optional[int] = None
    assigned_member_name: Optional[str] = None
    assigned_status: str
    failure_reason: Optional[str] = None
    inaccuracy_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ServiceOptionOut(BaseModel):
    provider_id: str
    provider_name: str
    service_type: Literal["cab", "auto", "hospital_shuttle", "pharmacy_delivery", "home_helper"]
    verification_scope: str
    estimated_cost: str
    eta_or_window: str
    cancellation_policy: str
    booking_mode: str = "Simulated Preview (requires explicit user approval)"
    notes: str


class FamilyPermissionOut(BaseModel):
    id: int
    family_member_id: int
    data_scope: str
    action_scope: str
    granted_at: datetime
    revoked_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PermissionGrantRequest(BaseModel):
    data_scope: DataScope
    action_scope: FamilyRole = "view"


class FamilyMemberInviteRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=40)
    relationship_label: Optional[str] = Field(default=None, max_length=80)
    role: FamilyRole = "view"
    data_scopes: list[DataScope] = Field(default_factory=lambda: ["checkins", "tasks"])
    escalation_order: int = Field(default=1, ge=1, le=20)
    availability_preferences: Optional[str] = Field(default=None, max_length=255)


class FamilyMemberUpdate(BaseModel):
    role: Optional[FamilyRole] = None
    relationship_label: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    escalation_order: Optional[int] = Field(default=None, ge=1, le=20)
    availability_preferences: Optional[str] = Field(default=None, max_length=255)


class FamilyMemberAcceptRequest(BaseModel):
    invite_code: str = Field(..., min_length=4, max_length=64)


class FamilyMemberOut(BaseModel):
    id: int
    owner_user_id: int
    member_user_id: Optional[int] = None
    name: str
    email: str
    phone: Optional[str] = None
    relationship_label: Optional[str] = None
    role: str
    invite_code: str
    invite_status: str
    escalation_order: int
    availability_preferences: Optional[str] = None
    created_at: datetime
    accepted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    active_permissions: list[FamilyPermissionOut] = Field(default_factory=list)


class CaregiverLinkOut(BaseModel):
    family_member_id: int
    owner_user_id: int
    owner_name: str
    owner_email: str
    role: str
    relationship_label: Optional[str] = None
    active_scopes: list[str] = Field(default_factory=list)
    action_scopes: list[str] = Field(default_factory=list)


class FamilyMessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    message_type: MessageType = "message"
    recipient_member_id: Optional[int] = None
    shared_with_family: bool = True
    related_object_type: Optional[str] = Field(default=None, max_length=50)
    related_object_id: Optional[int] = None


class FamilyMessageOut(BaseModel):
    id: int
    owner_user_id: int
    sender_user_id: Optional[int] = None
    sender_name: str
    sender_role: str
    recipient_member_id: Optional[int] = None
    message_type: str
    content: str
    shared_with_family: bool
    related_object_type: Optional[str] = None
    related_object_id: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FamilySummaryOut(BaseModel):
    owner_user_id: int
    owner_name: str
    period: Literal["daily", "weekly"]
    sharing_enabled: bool
    allowed_scopes: list[str] = Field(default_factory=list)
    reminders_summary: Optional[dict[str, Any]] = None
    medications_summary: Optional[dict[str, Any]] = None
    checkins_summary: Optional[dict[str, Any]] = None
    tasks_summary: Optional[dict[str, Any]] = None
    notice: Optional[str] = None


class AuditLogOut(BaseModel):
    id: int
    owner_user_id: int
    actor_user_id: Optional[int] = None
    actor_name: str
    actor_role: str
    action: str
    object_type: str
    object_id: Optional[int] = None
    reason: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    created_at: datetime


class CorrectionReportRequest(BaseModel):
    object_type: Literal["care_task", "reminder", "medication", "safety_checkin", "sos_event", "profile"]
    object_id: Optional[int] = None
    correction_note: str = Field(..., min_length=2, max_length=1000)
