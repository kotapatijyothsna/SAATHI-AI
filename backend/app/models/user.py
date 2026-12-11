"""User and UserProfile SQLAlchemy models."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(150), nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    reminders = relationship("Reminder", back_populates="user", cascade="all, delete-orphan")
    routine_tasks = relationship("RoutineTask", back_populates="user", cascade="all, delete-orphan")
    household_tasks = relationship("HouseholdTask", back_populates="user", cascade="all, delete-orphan")
    shopping_items = relationship("ShoppingListItem", back_populates="user", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    safety_checkins = relationship("SafetyCheckin", back_populates="user", cascade="all, delete-orphan")
    trusted_contacts = relationship("TrustedContact", back_populates="user", cascade="all, delete-orphan")
    social_reminders = relationship("SocialReminder", back_populates="user", cascade="all, delete-orphan")
    social_events = relationship("SocialEvent", back_populates="user", cascade="all, delete-orphan")
    event_reminders = relationship("EventReminder", back_populates="user", cascade="all, delete-orphan")
    medications = relationship("Medication", back_populates="user", cascade="all, delete-orphan")
    medication_reminders = relationship("MedicationReminder", back_populates="user", cascade="all, delete-orphan")
    emergency_events = relationship("EmergencyEvent", back_populates="user", cascade="all, delete-orphan")
    delivery_statuses = relationship("DeliveryStatus", back_populates="user", cascade="all, delete-orphan")
    notification_preferences = relationship(
        "NotificationPreferences",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    preferred_language = Column(String(20), default="en", nullable=False)
    timezone = Column(String(64), default="Asia/Kolkata", nullable=False)
    living_situation = Column(String(100), nullable=True)
    phone_number = Column(String(30), nullable=True)
    bio = Column(Text, nullable=True)
    notifications_enabled = Column(Boolean, default=True, nullable=False)
    font_scale = Column(String(20), default="normal", nullable=False)  # normal, large, xlarge
    high_contrast = Column(Boolean, default=False, nullable=False)
    captions_enabled = Column(Boolean, default=True, nullable=False)
    speech_rate = Column(Float, default=1.0, nullable=False)
    elderly_mode = Column(Boolean, default=False, nullable=False)
    low_literacy_mode = Column(Boolean, default=False, nullable=False)
    emergency_escalation_enabled = Column(Boolean, default=False, nullable=False)
    escalation_delay_minutes = Column(Integer, default=15, nullable=False)
    sos_test_mode_default = Column(Boolean, default=True, nullable=False)
    home_address = Column(Text, nullable=True)
    preferred_hospital = Column(String(200), nullable=True)
    emergency_medical_notes = Column(Text, nullable=True)
    share_address_in_emergency = Column(Boolean, default=True, nullable=False)
    share_medical_notes_in_emergency = Column(Boolean, default=False, nullable=False)
    monitoring_enabled = Column(Boolean, default=True, nullable=False)
    location_sharing_enabled = Column(Boolean, default=True, nullable=False)
    safety_paused = Column(Boolean, default=False, nullable=False)
    safety_paused_until = Column(DateTime(timezone=True), nullable=True)
    safety_pause_reason = Column(String(255), nullable=True)
    share_daily_summary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="profile")
