"""CareTask, FamilyMember, FamilyPermission, FamilyMessage, and AuditLog SQLAlchemy models."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class FamilyMember(Base):
    __tablename__ = "family_members"

    id = Column(Integer, primary_key=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    member_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    name = Column(String(150), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(40), nullable=True)
    relationship_label = Column(String(80), nullable=True)
    role = Column(String(30), default="view", nullable=False)  # view, approve, coordinate, emergency_contact
    invite_code = Column(String(64), unique=True, index=True, nullable=False)
    invite_status = Column(String(20), default="pending", nullable=False)  # pending, accepted, revoked
    escalation_order = Column(Integer, default=1, nullable=False)
    availability_preferences = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    permissions = relationship(
        "FamilyPermission",
        back_populates="family_member",
        cascade="all, delete-orphan",
    )


class FamilyPermission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    family_member_id = Column(
        Integer,
        ForeignKey("family_members.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    data_scope = Column(String(40), nullable=False)  # reminders, medications, checkins, location, tasks, summaries
    action_scope = Column(String(40), nullable=False)  # view, approve, coordinate, emergency_contact
    granted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    family_member = relationship("FamilyMember", back_populates="permissions")


class CareTask(Base):
    __tablename__ = "care_tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    task_type = Column(String(40), default="appointment", nullable=False)
    # Strict blueprint statuses: proposed, awaiting_approval, accepted, in_progress, completed, failed, cancelled
    status = Column(String(30), default="proposed", nullable=False)
    due_at = Column(DateTime(timezone=True), index=True, nullable=True)
    follow_up_date = Column(Date, nullable=True)
    follow_up_notes = Column(Text, nullable=True)
    location_name = Column(String(200), nullable=True)
    location_address = Column(Text, nullable=True)
    checklist_json = Column(Text, nullable=True)
    transport_provider = Column(String(150), nullable=True)
    estimated_cost = Column(String(100), nullable=True)
    cancellation_policy = Column(String(255), nullable=True)
    booking_status = Column(String(30), default="none", nullable=False)  # none, proposed, approved, booked_simulated, cancelled
    requires_approval = Column(Boolean, default=True, nullable=False)
    approval_state = Column(String(30), default="pending", nullable=False)  # not_required, pending, approved, rejected
    assigned_member_id = Column(
        Integer,
        ForeignKey("family_members.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    assigned_status = Column(String(30), default="unassigned", nullable=False)  # unassigned, offered, accepted, declined
    failure_reason = Column(Text, nullable=True)
    inaccuracy_note = Column(Text, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class FamilyMessage(Base):
    __tablename__ = "family_messages"

    id = Column(Integer, primary_key=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    sender_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    sender_name = Column(String(150), nullable=False)
    sender_role = Column(String(30), default="user", nullable=False)  # user, family
    recipient_member_id = Column(Integer, ForeignKey("family_members.id", ondelete="SET NULL"), nullable=True)
    message_type = Column(String(40), default="message", nullable=False)  # message, checkin_note, false_alarm_report, correction
    content = Column(Text, nullable=False)
    shared_with_family = Column(Boolean, default=True, nullable=False)
    related_object_type = Column(String(50), nullable=True)
    related_object_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name = Column(String(150), nullable=False)
    actor_role = Column(String(40), default="user", nullable=False)
    action = Column(String(80), nullable=False)
    object_type = Column(String(60), nullable=False)
    object_id = Column(Integer, nullable=True)
    reason = Column(Text, nullable=True)
    details_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
