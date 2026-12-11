"""Phase 2 schema models (SafetyCheckin, TrustedContact, SocialReminder, UserMemory)."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class SafetyCheckin(Base):
    __tablename__ = "safety_checkins"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    label = Column(String(150), default="Daily Check-in", nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    grace_period_minutes = Column(Integer, default=30, nullable=False)
    status = Column(String(30), default="pending", nullable=False)  # pending, confirmed, missed, test
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    is_test_mode = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="safety_checkins")


class TrustedContact(Base):
    __tablename__ = "trusted_contacts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(150), nullable=False)
    relationship_label = Column(String(80), nullable=True)
    phone = Column(String(40), nullable=True)
    email = Column(String(255), nullable=True)
    notify_consent = Column(Boolean, default=False, nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="trusted_contacts")


class SocialReminder(Base):
    __tablename__ = "social_reminders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    contact_name = Column(String(150), nullable=False)
    occasion_type = Column(String(50), default="call", nullable=False)  # birthday, call, occasion
    title = Column(String(200), nullable=False)
    event_date = Column(Date, nullable=False)
    is_recurring_yearly = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="social_reminders")


class UserMemory(Base):
    __tablename__ = "user_memories"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    category = Column(String(50), default="preference", nullable=False)
    key = Column(String(120), nullable=False)
    value = Column(Text, nullable=False)
    user_approved = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="memories")
