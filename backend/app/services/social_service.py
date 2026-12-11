"""Social connection reminders, events/meetings, attendance, and 1-day-before APScheduler service."""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from apscheduler.triggers.date import DateTrigger
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.companion import EventReminder, SocialEvent, SocialReminder
from backend.app.models.user import User
from backend.app.schemas.social import (
    SocialEventCreate,
    SocialEventUpdate,
    SocialReminderCreate,
    SocialReminderUpdate,
)
from backend.app.services import DeliveryStatusService, EmailService
from backend.app.services.notification_service import create_notification
from backend.app.services.scheduler_service import scheduler

logger = logging.getLogger("saathi.social")


def _get_tz(tz_name: Optional[str]) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except Exception:
        return ZoneInfo("UTC")


def _parse_hhmm(time_str: str) -> tuple[int, int]:
    parts = time_str.strip().split(":")
    return max(0, min(23, int(parts[0]))), max(0, min(59, int(parts[1])))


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


# ---- Social Events & Meetings (1-day-before + scheduled-time alerts) ----

def _fire_social_event_reminder_job(event_reminder_id: int) -> None:
    db = SessionLocal()
    try:
        er = db.query(EventReminder).filter(EventReminder.id == event_reminder_id).first()
        if not er or er.sent:
            return
        event = db.query(SocialEvent).filter(SocialEvent.id == er.social_event_id).first()
        if not event or event.attendance_status == "not_attending":
            return

        label = "Tomorrow's Event" if er.reminder_type == "day_before" else "Starting Now"
        when_str = f"{event.event_date.isoformat()} at {event.event_time}"
        loc = f" · Location/Link: {event.location_or_link}" if event.location_or_link else ""

        create_notification(
            db=db,
            user_id=er.user_id,
            title=f"{label}: {event.title}",
            message=f"{event.title} on {when_str}{loc}",
            notification_type="meeting",
            is_test=False,
        )

        user = db.query(User).filter(User.id == er.user_id).first()
        if user and user.profile and user.profile.notifications_enabled:
            dedupe = f"event_rem:{er.id}"
            if not DeliveryStatusService.has_duplicate_delivery(
                db=db,
                user_id=user.id,
                contact_name=user.full_name,
                channel="email",
                detail_prefix=dedupe,
                within_minutes=60 * 12,
            ):
                ok, detail = EmailService.send_email(
                    user.email,
                    f"SAATHI AI {label}: {event.title}",
                    (
                        f"Hello {user.full_name},\n\n"
                        f"Event: {event.title}\n"
                        f"Scheduled: {when_str}\n"
                        + (f"Location / Link: {event.location_or_link}\n" if event.location_or_link else "")
                        + f"Attendance status: {event.attendance_status}\n"
                        + (f"Notes: {event.notes}\n" if event.notes else "")
                        + "\n— SAATHI AI"
                    ),
                )
                DeliveryStatusService.record_delivery(
                    db=db,
                    user_id=user.id,
                    contact_name=user.full_name,
                    recipient_address=user.email,
                    channel="email",
                    delivery_state="delivered" if ok else "failed",
                    detail=f"{dedupe} | {detail}",
                )

        er.sent = True
        er.sent_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        logger.exception("Error firing social event reminder %s: %s", event_reminder_id, exc)
        db.rollback()
    finally:
        db.close()


def _schedule_event_reminder_job(er: EventReminder) -> Optional[str]:
    if not scheduler.running or er.sent:
        return None
    run_dt = er.scheduled_at
    if run_dt.tzinfo is None:
        run_dt = run_dt.replace(tzinfo=timezone.utc)
    if run_dt <= datetime.now(timezone.utc):
        return None
    job_id = f"social_event_rem_{er.id}"
    scheduler.add_job(
        _fire_social_event_reminder_job,
        trigger=DateTrigger(run_date=run_dt),
        args=[er.id],
        id=job_id,
        replace_existing=True,
        misfire_grace_time=300,
    )
    er.scheduler_job_id = job_id
    return job_id


def _cancel_event_jobs(db: Session, event: SocialEvent) -> None:
    for er in list(event.event_reminders):
        if scheduler.running and er.scheduler_job_id:
            try:
                scheduler.remove_job(er.scheduler_job_id)
            except Exception:
                pass
        db.delete(er)


def compute_event_reminder_datetimes(event: SocialEvent, tz_name: str) -> dict[str, datetime]:
    """Compute exact 1-day-before and at-event-time UTC datetimes in user's local timezone."""
    tz = _get_tz(tz_name)
    hh, mm = _parse_hhmm(event.event_time)
    local_event_dt = datetime.combine(event.event_date, time(hh, mm), tzinfo=tz)
    local_day_before = local_event_dt - timedelta(days=1)
    result = {
        "day_before": local_day_before.astimezone(timezone.utc),
    }
    if event.reminder_at_event_time:
        result["at_event_time"] = local_event_dt.astimezone(timezone.utc)
    return result


def _rebuild_event_reminders(db: Session, user: User, event: SocialEvent) -> None:
    _cancel_event_jobs(db, event)
    db.flush()

    if event.attendance_status == "not_attending":
        db.commit()
        return

    tz_name = user.profile.timezone if user.profile and user.profile.timezone else "Asia/Kolkata"
    targets = compute_event_reminder_datetimes(event, tz_name)
    now_utc = datetime.now(timezone.utc)

    for r_type, sched_utc in targets.items():
        if sched_utc <= now_utc - timedelta(minutes=1):
            continue
        er = EventReminder(
            user_id=user.id,
            social_event_id=event.id,
            reminder_type=r_type,
            scheduled_at=sched_utc,
            sent=False,
        )
        db.add(er)
        db.flush()
        _schedule_event_reminder_job(er)

    db.commit()
    db.refresh(event)


def list_social_events(db: Session, user_id: int) -> list[SocialEvent]:
    return (
        db.query(SocialEvent)
        .filter(SocialEvent.user_id == user_id)
        .order_by(SocialEvent.event_date.asc(), SocialEvent.event_time.asc())
        .all()
    )


def get_social_event(db: Session, user_id: int, event_id: int) -> Optional[SocialEvent]:
    return (
        db.query(SocialEvent)
        .filter(SocialEvent.id == event_id, SocialEvent.user_id == user_id)
        .first()
    )


def create_social_event(db: Session, user: User, data: SocialEventCreate) -> SocialEvent:
    ev = SocialEvent(
        user_id=user.id,
        title=data.title.strip(),
        description=data.description.strip() if data.description else None,
        event_date=data.event_date,
        event_time=data.event_time.strip(),
        location_or_link=data.location_or_link.strip() if data.location_or_link else None,
        notes=data.notes.strip() if data.notes else None,
        attendance_status=data.attendance_status,
        reminder_at_event_time=data.reminder_at_event_time,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    _rebuild_event_reminders(db, user, ev)
    return ev


def update_social_event(db: Session, user: User, ev: SocialEvent, data: SocialEventUpdate) -> SocialEvent:
    updates = data.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(ev, k, v)
    db.commit()
    db.refresh(ev)
    _rebuild_event_reminders(db, user, ev)
    return ev


def delete_social_event(db: Session, ev: SocialEvent) -> None:
    _cancel_event_jobs(db, ev)
    db.delete(ev)
    db.commit()


def sync_social_event_reminders_from_db() -> int:
    db = SessionLocal()
    count = 0
    try:
        pending = (
            db.query(EventReminder)
            .filter(EventReminder.sent.is_(False))
            .all()
        )
        for er in pending:
            if _schedule_event_reminder_job(er):
                count += 1
        db.commit()
        return count
    except Exception as exc:
        logger.warning("Could not sync social event reminders on startup: %s", exc)
        db.rollback()
        return 0
    finally:
        db.close()
