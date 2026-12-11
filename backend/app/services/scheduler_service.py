"""APScheduler integration for SAATHI AI reminders persisted in SQLAlchemy."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.date import DateTrigger

from backend.app.database import SessionLocal
from backend.app.models.notification import Notification
from backend.app.models.reminder import Reminder
from backend.app.models.user import User

logger = logging.getLogger("saathi.scheduler")

scheduler = BackgroundScheduler(timezone=timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _next_occurrence(current_dt: datetime, pattern: Optional[str]) -> Optional[datetime]:
    if pattern == "hourly":
        return current_dt + timedelta(hours=1)
    if pattern == "daily":
        return current_dt + timedelta(days=1)
    if pattern == "weekly":
        return current_dt + timedelta(weeks=1)
    return None


def _fire_reminder_job(reminder_id: int) -> None:
    """Job callback triggered by APScheduler when a reminder becomes due."""
    db = SessionLocal()
    try:
        reminder = db.query(Reminder).filter(Reminder.id == reminder_id).first()
        if not reminder or reminder.is_completed:
            return

        notif = Notification(
            user_id=reminder.user_id,
            title=f"Reminder: {reminder.title}",
            message=reminder.description or f"Scheduled {reminder.category} reminder is due now.",
            notification_type="reminder",
            is_read=False,
            is_test=False,
        )
        db.add(notif)

        user = db.query(User).filter(User.id == reminder.user_id).first()
        if user:
            from backend.app.services import EmailService

            EmailService.send_reminder_email(db, user, reminder)

        if reminder.is_recurring and reminder.recurrence_pattern:
            next_dt = _next_occurrence(_ensure_utc(reminder.remind_at), reminder.recurrence_pattern)
            if next_dt is not None:
                reminder.remind_at = next_dt
                reminder.notified = False
                db.commit()
                schedule_reminder(reminder)
                return

        reminder.notified = True
        db.commit()
    except Exception as exc:
        logger.exception("Error firing reminder %s: %s", reminder_id, exc)
        db.rollback()
    finally:
        db.close()


def schedule_reminder(reminder: Reminder) -> Optional[str]:
    """Schedule or reschedule a reminder job in APScheduler."""
    if not scheduler.running:
        return None
    if reminder.is_completed:
        cancel_reminder(reminder.id)
        return None

    job_id = f"reminder_{reminder.id}"
    run_date = _ensure_utc(reminder.remind_at)
    now = datetime.now(timezone.utc)
    if run_date < now:
        # Fire slightly in the future if already slightly overdue and not yet notified
        if not reminder.notified:
            run_date = now + timedelta(seconds=2)
        else:
            return None

    scheduler.add_job(
        _fire_reminder_job,
        trigger=DateTrigger(run_date=run_date),
        args=[reminder.id],
        id=job_id,
        replace_existing=True,
        misfire_grace_time=300,
    )
    return job_id


def cancel_reminder(reminder_id: int) -> None:
    """Remove a reminder job from APScheduler if present."""
    if not scheduler.running:
        return
    job_id = f"reminder_{reminder_id}"
    try:
        scheduler.remove_job(job_id)
    except Exception:
        pass


def sync_all_reminders_from_db() -> int:
    """Load all pending uncompleted reminders from the database into APScheduler."""
    db = SessionLocal()
    scheduled_count = 0
    try:
        pending = (
            db.query(Reminder)
            .filter(Reminder.is_completed.is_(False), Reminder.notified.is_(False))
            .all()
        )
        for reminder in pending:
            job_id = schedule_reminder(reminder)
            if job_id:
                reminder.scheduler_job_id = job_id
                scheduled_count += 1
        db.commit()
        logger.info("Synced %d pending reminder(s) from database into APScheduler.", scheduled_count)
        return scheduled_count
    except Exception as exc:
        logger.exception("Failed syncing reminders on startup: %s", exc)
        db.rollback()
        return 0
    finally:
        db.close()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.start()
        sync_all_reminders_from_db()
        try:
            from backend.app.models.companion import SafetyCheckin
            from backend.app.services import CheckInScheduler, medication_service, social_service
            from backend.app.services.safety_service import schedule_safety_checkin

            db = SessionLocal()
            try:
                pending_checkins = (
                    db.query(SafetyCheckin)
                    .filter(SafetyCheckin.status.in_(["pending", "test"]))
                    .all()
                )
                for chk in pending_checkins:
                    schedule_safety_checkin(chk)
            finally:
                db.close()
            CheckInScheduler.sync_routine_reminders()
            medication_service.sync_medication_reminders_from_db()
            social_service.sync_social_event_reminders_from_db()
        except Exception as exc:
            logger.warning("Could not sync scheduled companions on startup: %s", exc)
        scheduler.add_job(
            _expire_journey_offers_job,
            "interval",
            minutes=5,
            id="journey_offer_expiry",
            replace_existing=True,
        )


def _expire_journey_offers_job() -> None:
    """Responsibility allocator: unanswered offers time out and move to the next eligible person."""
    from backend.app.services.journey_service import process_expired_offers

    db = SessionLocal()
    try:
        moved = process_expired_offers(db)
        if moved:
            logger.info("Re-allocated %s expired journey offer(s)", moved)
    except Exception as exc:
        logger.exception("Journey offer expiry job failed: %s", exc)
        db.rollback()
    finally:
        db.close()


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
