"""Universal AI Care Journey models:
- CareJourneyCategory (extensible category catalog)
- CareJourney (universal journey record, compatible with existing orchestrator steps)
- CareJourneyTask (trackable tasks with due date, priority, reminder settings)
- CareJourneyProgress (progress snapshots and milestone insights)
- CareJourneyCheckIn (daily mood/energy/feedback check-ins)
- CareJourneyReminder (links journey tasks to SAATHI APScheduler reminders & medication escalation)
- JourneyStep & JourneyChangeProposal (preserved for visit/refill orchestrator workflow)
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class CareJourneyCategory(Base):
    __tablename__ = "care_journey_categories"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(60), unique=True, index=True, nullable=False)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    icon = Column(String(60), default="HeartPulse", nullable=False)
    color = Column(String(40), default="primary", nullable=False)
    recommended_agents = Column(Text, default="[]", nullable=False)  # JSON list of agent keys
    sample_prompts = Column(Text, default="[]", nullable=False)  # JSON list of example prompts
    is_active = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    journeys = relationship("CareJourney", back_populates="category_rel")


class CareJourney(Base):
    __tablename__ = "care_journeys"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    category_id = Column(Integer, ForeignKey("care_journey_categories.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(60), default="medical_care", index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    journey_type = Column(String(40), default="universal", nullable=False)  # universal, appointment, refill
    request_text = Column(Text, nullable=False)
    # active, paused, completed, cancelled, needs_details, partially_completed, failed
    status = Column(String(30), default="active", nullable=False)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    ai_plan_json = Column(Text, nullable=True)  # structured AI plan payload
    ai_summary = Column(Text, nullable=True)
    progress_percentage = Column(Float, default=0.0, nullable=False)
    reminder_preferences_json = Column(Text, nullable=True)
    agents_used_json = Column(Text, nullable=True)

    # Legacy/orchestrator visit & refill fields preserved for backward compatibility
    appointment_at = Column(DateTime(timezone=True), nullable=True)
    location_name = Column(String(200), nullable=True)
    purpose = Column(String(200), nullable=True)
    needs_transport = Column(Boolean, default=False, nullable=False)
    needs_companion = Column(Boolean, default=False, nullable=False)
    extraction_source = Column(String(20), default="rules", nullable=False)  # llm, rules, user, gemini
    reminder_id = Column(Integer, ForeignKey("reminders.id", ondelete="SET NULL"), nullable=True)
    idempotency_key = Column(String(80), nullable=True, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    category_rel = relationship("CareJourneyCategory", back_populates="journeys")
    tasks = relationship(
        "CareJourneyTask",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="CareJourneyTask.order_index, CareJourneyTask.id",
    )
    progress_logs = relationship(
        "CareJourneyProgress",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="CareJourneyProgress.recorded_at.desc(), CareJourneyProgress.id.desc()",
    )
    check_ins = relationship(
        "CareJourneyCheckIn",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="CareJourneyCheckIn.checked_in_at.desc(), CareJourneyCheckIn.id.desc()",
    )
    journey_reminders = relationship(
        "CareJourneyReminder",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="CareJourneyReminder.remind_at.asc(), CareJourneyReminder.id.asc()",
    )
    steps = relationship(
        "JourneyStep",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="JourneyStep.order_index",
    )
    proposals = relationship(
        "JourneyChangeProposal",
        back_populates="journey",
        cascade="all, delete-orphan",
        order_by="JourneyChangeProposal.id",
    )


class CareJourneyTask(Base):
    __tablename__ = "care_journey_tasks"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    task_category = Column(String(50), default="general", nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(30), default="pending", nullable=False)  # pending, in_progress, completed, missed, skipped
    is_completed = Column(Boolean, default=False, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    priority = Column(String(20), default="medium", nullable=False)  # low, medium, high
    frequency = Column(String(30), default="once", nullable=False)  # once, daily, weekly
    reminder_enabled = Column(Boolean, default=False, nullable=False)
    reminder_time = Column(String(10), nullable=True)  # HH:MM
    reminder_settings_json = Column(Text, nullable=True)
    order_index = Column(Integer, default=0, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    journey = relationship("CareJourney", back_populates="tasks")
    linked_reminders = relationship(
        "CareJourneyReminder",
        back_populates="task",
        cascade="all, delete-orphan",
    )


class CareJourneyProgress(Base):
    __tablename__ = "care_journey_progress"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    total_tasks = Column(Integer, default=0, nullable=False)
    completed_tasks = Column(Integer, default=0, nullable=False)
    pending_tasks = Column(Integer, default=0, nullable=False)
    missed_tasks = Column(Integer, default=0, nullable=False)
    progress_percentage = Column(Float, default=0.0, nullable=False)
    milestone_note = Column(Text, nullable=True)
    ai_recommendation = Column(Text, nullable=True)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    journey = relationship("CareJourney", back_populates="progress_logs")


class CareJourneyCheckIn(Base):
    __tablename__ = "care_journey_checkins"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    mood_score = Column(Integer, nullable=True)  # 1-5
    energy_level = Column(Integer, nullable=True)  # 1-5
    status_label = Column(String(40), default="okay", nullable=False)  # great, good, okay, stressed, needs_help
    notes = Column(Text, nullable=True)
    feedback = Column(Text, nullable=True)
    ai_response = Column(Text, nullable=True)
    checked_in_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    journey = relationship("CareJourney", back_populates="check_ins")


class CareJourneyReminder(Base):
    __tablename__ = "care_journey_reminders"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    task_id = Column(Integer, ForeignKey("care_journey_tasks.id", ondelete="CASCADE"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    reminder_id = Column(Integer, ForeignKey("reminders.id", ondelete="SET NULL"), nullable=True)
    medication_id = Column(Integer, ForeignKey("medications.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    remind_at = Column(DateTime(timezone=True), nullable=False)
    reminder_type = Column(String(40), default="general", nullable=False)
    is_recurring = Column(Boolean, default=False, nullable=False)
    recurrence_pattern = Column(String(30), nullable=True)
    escalate_on_miss = Column(Boolean, default=False, nullable=False)
    status = Column(String(30), default="scheduled", nullable=False)  # scheduled, sent, completed, missed, cancelled
    escalated_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    journey = relationship("CareJourney", back_populates="journey_reminders")
    task = relationship("CareJourneyTask", back_populates="linked_reminders")


class JourneyStep(Base):
    __tablename__ = "journey_steps"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    step_key = Column(String(40), nullable=False)
    step_type = Column(String(40), nullable=False)
    title = Column(String(200), nullable=False)
    detail = Column(Text, nullable=True)
    order_index = Column(Integer, default=0, nullable=False)
    depends_on = Column(String(255), default="", nullable=False)
    status = Column(String(30), default="proposed", nullable=False)
    requires_approval = Column(Boolean, default=False, nullable=False)
    uses_provider = Column(Boolean, default=False, nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=True)
    owner_member_id = Column(Integer, ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True)
    owner_status = Column(String(20), default="unassigned", nullable=False)
    offer_expires_at = Column(DateTime(timezone=True), nullable=True)
    declined_member_ids = Column(String(255), default="", nullable=False)
    provider_name = Column(String(150), nullable=True)
    provider_reference = Column(String(80), nullable=True)
    estimated_cost = Column(String(100), nullable=True)
    cancellation_policy = Column(String(255), nullable=True)
    verified_by = Column(String(150), nullable=True)
    verification_note = Column(Text, nullable=True)
    failure_reason = Column(Text, nullable=True)
    needs_reconfirmation = Column(Boolean, default=False, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    journey = relationship("CareJourney", back_populates="steps")


class JourneyChangeProposal(Base):
    __tablename__ = "journey_change_proposals"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    change_type = Column(String(30), default="reschedule", nullable=False)
    old_value = Column(String(80), nullable=True)
    new_value = Column(String(80), nullable=True)
    impacts_json = Column(Text, nullable=False)
    status = Column(String(20), default="pending", nullable=False)
    proposed_by = Column(String(150), nullable=True)
    decided_by = Column(String(150), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at = Column(DateTime(timezone=True), nullable=True)

    journey = relationship("CareJourney", back_populates="proposals")
