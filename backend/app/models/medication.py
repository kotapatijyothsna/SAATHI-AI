"""Medication and MedicationReminder SQLAlchemy models."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Medication(Base):
    __tablename__ = "medications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(200), nullable=False)
    tablets_per_dose = Column(Integer, default=1, nullable=False)
    dosage_instructions = Column(Text, nullable=False)
    scheduled_time = Column(String(10), nullable=False)  # HH:MM
    frequency = Column(String(50), default="once_daily", nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="medications")
    reminders = relationship(
        "MedicationReminder",
        back_populates="medication",
        cascade="all, delete-orphan",
    )


class MedicationReminder(Base):
    __tablename__ = "medication_reminders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    medication_id = Column(
        Integer,
        ForeignKey("medications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    scheduled_at = Column(DateTime(timezone=True), index=True, nullable=False)
    status = Column(String(30), default="pending", nullable=False)  # pending, completed, missed
    completed_at = Column(DateTime(timezone=True), nullable=True)
    notified = Column(Boolean, default=False, nullable=False)
    scheduler_job_id = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="medication_reminders")
    medication = relationship("Medication", back_populates="reminders")
