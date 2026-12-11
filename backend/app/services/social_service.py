"""Social connection reminders service."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.companion import SocialReminder
from backend.app.schemas.social import SocialReminderCreate, SocialReminderUpdate


def list_social_reminders(db: Session, user_id: int) -> list[SocialReminder]:
    return (
        db.query(SocialReminder)
        .filter(SocialReminder.user_id == user_id)
        .order_by(SocialReminder.is_completed.asc(), SocialReminder.event_date.asc())
        .all()
    )


def get_social_reminder(db: Session, user_id: int, reminder_id: int) -> Optional[SocialReminder]:
    return (
        db.query(SocialReminder)
        .filter(SocialReminder.id == reminder_id, SocialReminder.user_id == user_id)
        .first()
    )


def create_social_reminder(db: Session, user_id: int, data: SocialReminderCreate) -> SocialReminder:
    item = SocialReminder(
        user_id=user_id,
        contact_name=data.contact_name.strip(),
        occasion_type=data.occasion_type,
        title=data.title.strip(),
        event_date=data.event_date,
        is_recurring_yearly=data.is_recurring_yearly,
        notes=data.notes.strip() if data.notes else None,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_social_reminder(db: Session, item: SocialReminder, data: SocialReminderUpdate) -> SocialReminder:
    updates = data.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


def delete_social_reminder(db: Session, item: SocialReminder) -> None:
    db.delete(item)
    db.commit()
