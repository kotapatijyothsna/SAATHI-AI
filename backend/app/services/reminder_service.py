"""Reminder CRUD and completion service."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.reminder import Reminder
from backend.app.schemas.reminder import ReminderCreate, ReminderUpdate
from backend.app.services.scheduler_service import cancel_reminder, schedule_reminder


def _normalize_dt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def list_reminders(
    db: Session,
    user_id: int,
    status_filter: Optional[str] = None,
    category: Optional[str] = None,
) -> list[Reminder]:
    query = db.query(Reminder).filter(Reminder.user_id == user_id)
    if status_filter == "upcoming":
        query = query.filter(Reminder.is_completed.is_(False))
    elif status_filter == "completed":
        query = query.filter(Reminder.is_completed.is_(True))
    if category:
        query = query.filter(Reminder.category == category)
    return query.order_by(Reminder.is_completed.asc(), Reminder.remind_at.asc()).all()


def get_reminder(db: Session, user_id: int, reminder_id: int) -> Optional[Reminder]:
    return (
        db.query(Reminder)
        .filter(Reminder.id == reminder_id, Reminder.user_id == user_id)
        .first()
    )


def create_reminder(db: Session, user_id: int, data: ReminderCreate) -> Reminder:
    reminder = Reminder(
        user_id=user_id,
        title=data.title.strip(),
        description=data.description.strip() if data.description else None,
        category=data.category,
        remind_at=_normalize_dt(data.remind_at),
        is_recurring=data.is_recurring,
        recurrence_pattern=data.recurrence_pattern if data.is_recurring else None,
    )
    db.add(reminder)
    db.commit()
    db.refresh(reminder)

    job_id = schedule_reminder(reminder)
    if job_id:
        reminder.scheduler_job_id = job_id
        db.commit()
        db.refresh(reminder)
    return reminder


def update_reminder(db: Session, reminder: Reminder, data: ReminderUpdate) -> Reminder:
    update_fields = data.model_dump(exclude_unset=True)
    if "remind_at" in update_fields and update_fields["remind_at"] is not None:
        update_fields["remind_at"] = _normalize_dt(update_fields["remind_at"])
        reminder.notified = False
    if "is_completed" in update_fields:
        completed = bool(update_fields["is_completed"])
        reminder.completed_at = datetime.now(timezone.utc) if completed else None

    for key, value in update_fields.items():
        setattr(reminder, key, value)

    if not reminder.is_recurring:
        reminder.recurrence_pattern = None

    db.commit()
    db.refresh(reminder)

    if reminder.is_completed:
        cancel_reminder(reminder.id)
    else:
        job_id = schedule_reminder(reminder)
        if job_id:
            reminder.scheduler_job_id = job_id
            db.commit()
            db.refresh(reminder)
    return reminder


def toggle_complete_reminder(db: Session, reminder: Reminder, completed: Optional[bool] = None) -> Reminder:
    new_state = (not reminder.is_completed) if completed is None else completed
    reminder.is_completed = new_state
    reminder.completed_at = datetime.now(timezone.utc) if new_state else None
    db.commit()
    db.refresh(reminder)

    if new_state:
        cancel_reminder(reminder.id)
    else:
        schedule_reminder(reminder)
    return reminder


def delete_reminder(db: Session, reminder: Reminder) -> None:
    reminder_id = reminder.id
    db.delete(reminder)
    db.commit()
    cancel_reminder(reminder_id)
