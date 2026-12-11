"""Care Journey Orchestrator models: CareJourney, JourneyStep (with dependencies), JourneyChangeProposal.

A journey turns one natural-language request ("I have a hospital appointment tomorrow at 10, I need a ride")
into dependent steps. Each step moves along an explicit verification ladder so the UI never shows a
simulated or merely-requested action as completed.
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class CareJourney(Base):
    __tablename__ = "care_journeys"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    journey_type = Column(String(40), default="appointment", nullable=False)  # appointment, refill
    request_text = Column(Text, nullable=False)
    # needs_details, active, completed, partially_completed, failed, cancelled (derived from steps once active)
    status = Column(String(30), default="needs_details", nullable=False)
    appointment_at = Column(DateTime(timezone=True), nullable=True)
    location_name = Column(String(200), nullable=True)
    purpose = Column(String(200), nullable=True)
    needs_transport = Column(Boolean, default=False, nullable=False)
    needs_companion = Column(Boolean, default=False, nullable=False)
    extraction_source = Column(String(20), default="rules", nullable=False)  # llm, rules, user
    reminder_id = Column(Integer, ForeignKey("reminders.id", ondelete="SET NULL"), nullable=True)
    idempotency_key = Column(String(80), nullable=True, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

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


class JourneyStep(Base):
    __tablename__ = "journey_steps"

    id = Column(Integer, primary_key=True, index=True)
    journey_id = Column(Integer, ForeignKey("care_journeys.id", ondelete="CASCADE"), index=True, nullable=False)
    step_key = Column(String(40), nullable=False)  # confirm_appointment, arrange_transport, ...
    step_type = Column(String(40), nullable=False)  # confirmation, transport, companion, documents, attend, follow_up
    title = Column(String(200), nullable=False)
    detail = Column(Text, nullable=True)
    order_index = Column(Integer, default=0, nullable=False)
    depends_on = Column(String(255), default="", nullable=False)  # comma-separated step_keys
    # Verification ladder: proposed -> awaiting_approval -> approved -> submitted -> provider_confirmed -> completed
    # Terminal alternatives: failed, cancelled, skipped
    status = Column(String(30), default="proposed", nullable=False)
    requires_approval = Column(Boolean, default=False, nullable=False)
    uses_provider = Column(Boolean, default=False, nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=True)
    owner_member_id = Column(Integer, ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True)
    owner_status = Column(String(20), default="unassigned", nullable=False)  # unassigned, offered, accepted, declined, self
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
    impacts_json = Column(Text, nullable=False)  # list of {step_key, title, change, effect}
    status = Column(String(20), default="pending", nullable=False)  # pending, applied, rejected
    proposed_by = Column(String(150), nullable=True)
    decided_by = Column(String(150), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_at = Column(DateTime(timezone=True), nullable=True)

    journey = relationship("CareJourney", back_populates="proposals")
