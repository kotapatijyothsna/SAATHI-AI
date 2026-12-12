"""Pydantic schemas for Universal AI Care Journey APIs (/api/v1/care-journeys)."""

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

JourneyStatusV1 = Literal["active", "paused", "completed", "cancelled"]
TaskPriority = Literal["low", "medium", "high"]
TaskStatus = Literal["pending", "in_progress", "completed", "missed", "skipped"]
TaskFrequency = Literal["once", "daily", "weekly"]
CheckInStatusLabel = Literal["great", "good", "okay", "stressed", "needs_help"]


class CareJourneyCategoryOut(BaseModel):
    id: int
    slug: str
    name: str
    description: str
    icon: str
    color: str
    recommended_agents: list[str] = Field(default_factory=list)
    sample_prompts: list[str] = Field(default_factory=list)
    is_active: bool = True
    sort_order: int = 0


class CareJourneyCategoryCreate(BaseModel):
    slug: str = Field(..., min_length=2, max_length=60, pattern=r"^[a-z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(..., min_length=5, max_length=500)
    icon: str = Field(default="HeartPulse", max_length=60)
    color: str = Field(default="primary", max_length=40)
    recommended_agents: list[str] = Field(default_factory=lambda: ["routine"])
    sample_prompts: list[str] = Field(default_factory=list)


class ReminderPreferencesIn(BaseModel):
    enabled: bool = True
    preferred_time: str = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")
    frequency: TaskFrequency = "daily"
    escalate_missed_medication: bool = False


class CareJourneyCreateV1(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=3, max_length=2000)
    category: str = Field(default="medical_care", min_length=2, max_length=60)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    reminder_preferences: ReminderPreferencesIn = Field(default_factory=ReminderPreferencesIn)
    idempotency_key: Optional[str] = Field(default=None, max_length=80)
    auto_generate_plan: bool = False


class CareJourneyUpdateV1(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, min_length=3, max_length=2000)
    category: Optional[str] = Field(default=None, min_length=2, max_length=60)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[JourneyStatusV1] = None
    reminder_preferences: Optional[ReminderPreferencesIn] = None


class CareJourneyTaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    task_category: str = Field(default="general", max_length=50)
    due_at: Optional[datetime] = None
    priority: TaskPriority = "medium"
    frequency: TaskFrequency = "once"
    reminder_enabled: bool = False
    reminder_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    escalate_on_miss: bool = False
    notes: Optional[str] = Field(default=None, max_length=500)


class CareJourneyTaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    due_at: Optional[datetime] = None
    status: Optional[TaskStatus] = None
    is_completed: Optional[bool] = None
    priority: Optional[TaskPriority] = None
    frequency: Optional[TaskFrequency] = None
    reminder_enabled: Optional[bool] = None
    reminder_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    notes: Optional[str] = Field(default=None, max_length=500)


class CareJourneyTaskOut(BaseModel):
    id: int
    journey_id: int
    user_id: int
    title: str
    description: Optional[str] = None
    task_category: str
    due_at: Optional[datetime] = None
    status: str
    is_completed: bool
    completed_at: Optional[datetime] = None
    priority: str
    frequency: str
    reminder_enabled: bool
    reminder_time: Optional[str] = None
    order_index: int
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CareJourneyProgressOut(BaseModel):
    id: int
    journey_id: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    missed_tasks: int
    progress_percentage: float
    milestone_note: Optional[str] = None
    ai_recommendation: Optional[str] = None
    recorded_at: datetime


class CareJourneyCheckInCreate(BaseModel):
    mood_score: Optional[int] = Field(default=None, ge=1, le=5)
    energy_level: Optional[int] = Field(default=None, ge=1, le=5)
    status_label: CheckInStatusLabel = "okay"
    notes: Optional[str] = Field(default=None, max_length=1000)
    feedback: Optional[str] = Field(default=None, max_length=1000)
    apply_ai_adjustments: bool = True


class CareJourneyCheckInOut(BaseModel):
    id: int
    journey_id: int
    mood_score: Optional[int] = None
    energy_level: Optional[int] = None
    status_label: str
    notes: Optional[str] = None
    feedback: Optional[str] = None
    ai_response: Optional[str] = None
    checked_in_at: datetime


class CareJourneyReminderOut(BaseModel):
    id: int
    journey_id: int
    task_id: Optional[int] = None
    reminder_id: Optional[int] = None
    title: str
    remind_at: datetime
    reminder_type: str
    is_recurring: bool
    recurrence_pattern: Optional[str] = None
    escalate_on_miss: bool
    status: str
    escalated_at: Optional[datetime] = None


class CareJourneyV1Out(BaseModel):
    id: int
    user_id: int
    title: str
    description: Optional[str] = None
    category: str
    category_name: str
    category_icon: str
    status: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    ai_plan: Optional[dict[str, Any]] = None
    ai_summary: Optional[str] = None
    progress_percentage: float
    extraction_source: str
    agents_used: list[str] = Field(default_factory=list)
    reminder_preferences: dict[str, Any] = Field(default_factory=dict)
    task_counts: dict[str, int] = Field(default_factory=dict)
    tasks: list[CareJourneyTaskOut] = Field(default_factory=list)
    reminders: list[CareJourneyReminderOut] = Field(default_factory=list)
    check_ins: list[CareJourneyCheckInOut] = Field(default_factory=list)
    progress_history: list[CareJourneyProgressOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class GeneratePlanRequest(BaseModel):
    regenerate: bool = False
    allow_demo_fallback: bool = True


class GeneratePlanResponse(BaseModel):
    journey: CareJourneyV1Out
    ai_generated: bool
    generation_source: Literal["gemini", "demo_template"]
    agents_used: list[str] = Field(default_factory=list)
    notice: Optional[str] = None


class CareJourneySummaryOut(BaseModel):
    journey_id: int
    summary: str
    highlights: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    ai_generated: bool = False
    generation_source: str = "summary"


class CareJourneyProgressResponse(BaseModel):
    journey_id: int
    progress_percentage: float
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    missed_tasks: int
    skipped_tasks: int
    history: list[CareJourneyProgressOut] = Field(default_factory=list)


class CareJourneyDashboardOut(BaseModel):
    total_journeys: int
    active_journeys: int
    paused_journeys: int
    completed_journeys: int
    total_tasks: int
    pending_tasks: int
    completed_tasks: int
    overall_progress: float
    counts_by_category: dict[str, int] = Field(default_factory=dict)
