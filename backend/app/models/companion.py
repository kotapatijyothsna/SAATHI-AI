"""Safety, TrustedContact, SocialEvent, EventReminder, SOSAlert, and DeliveryStatus models."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text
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
    preferred_channels = Column(String(30), default="email", nullable=False)  # email, whatsapp, both
    email_verified = Column(Boolean, default=False, nullable=False)
    phone_verified = Column(Boolean, default=False, nullable=False)
    notify_consent = Column(Boolean, default=False, nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    escalation_order = Column(Integer, default=1, nullable=False)
    availability_preferences = Column(String(255), nullable=True)
    is_available = Column(Boolean, default=True, nullable=False)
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


class SocialEvent(Base):
    __tablename__ = "social_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    event_date = Column(Date, index=True, nullable=False)
    event_time = Column(String(10), nullable=False)  # HH:MM
    location_or_link = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    attendance_status = Column(String(30), default="pending", nullable=False)  # attending, not_attending, pending
    reminder_at_event_time = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="social_events")
    event_reminders = relationship(
        "EventReminder",
        back_populates="social_event",
        cascade="all, delete-orphan",
    )


class EventReminder(Base):
    __tablename__ = "event_reminders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    social_event_id = Column(
        Integer,
        ForeignKey("social_events.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reminder_type = Column(String(30), default="day_before", nullable=False)  # day_before, at_event_time
    scheduled_at = Column(DateTime(timezone=True), index=True, nullable=False)
    sent = Column(Boolean, default=False, nullable=False)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    scheduler_job_id = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="event_reminders")
    social_event = relationship("SocialEvent", back_populates="event_reminders")


class EmergencyEvent(Base):
    __tablename__ = "emergency_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    trigger_source = Column(String(50), default="sos_button", nullable=False)
    status = Column(String(40), default="active", nullable=False)
    is_test_mode = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    location_accuracy_meters = Column(Float, nullable=True)
    maps_url = Column(String(500), nullable=True)
    selected_contact_ids_json = Column(Text, nullable=True)
    acknowledged_by_name = Column(String(150), nullable=True)
    is_false_alarm = Column(Boolean, default=False, nullable=False)
    false_alarm_reason = Column(Text, nullable=True)
    reported_by_name = Column(String(150), nullable=True)
    triggered_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="emergency_events")
    deliveries = relationship("DeliveryStatus", back_populates="emergency_event", cascade="all, delete-orphan")


class DeliveryStatus(Base):
    __tablename__ = "delivery_statuses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    emergency_event_id = Column(Integer, ForeignKey("emergency_events.id", ondelete="CASCADE"), nullable=True)
    checkin_id = Column(Integer, ForeignKey("safety_checkins.id", ondelete="CASCADE"), nullable=True)
    trusted_contact_id = Column(Integer, ForeignKey("trusted_contacts.id", ondelete="SET NULL"), nullable=True)
    contact_name = Column(String(150), nullable=False)
    recipient_address = Column(String(255), nullable=True)
    channel = Column(String(40), default="in_app", nullable=False)  # email, whatsapp, in_app
    delivery_state = Column(String(40), default="delivered", nullable=False)
    acknowledged = Column(Boolean, default=False, nullable=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="delivery_statuses")
    emergency_event = relationship("EmergencyEvent", back_populates="deliveries")


# Clear domain aliases requested in schema spec
SOSAlert = EmergencyEvent
NotificationDeliveryStatus = DeliveryStatus
