"""CheckInScheduler: safety check-in escalation and routine reminder email scheduling."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from backend.app.database import SessionLocal
from backend.app.models.companion import EmergencyEvent, SafetyCheckin
from backend.app.models.routine import RoutineTask
from backend.app.models.user import User
from backend.app.services import EmailService, EmergencyEscalationService
from backend.app.services.notification_service import create_notification
from backend.app.services.scheduler_service import scheduler

logger = logging.getLogger("saathi.checkin_scheduler")


def handle_missed_checkin_escalation(checkin_id: int) -> None:
    """Handle delayed escalation ONLY if user enabled emergency_escalation_enabled and still unconfirmed."""
    db = SessionLocal()
    try:
        checkin = db.query(SafetyCheckin).filter(SafetyCheckin.id == checkin_id).first()
        if not checkin or checkin.status == "confirmed":
            return

        user = db.query(User).filter(User.id == checkin.user_id).first()
        if not user or not user.profile or not user.profile.emergency_escalation_enabled:
            return
        if not user.profile.monitoring_enabled or user.profile.safety_paused:
            return

        # Prevent duplicate escalation for the same check-in
        marker = f"[checkin:{checkin.id}]"
        existing = (
            db.query(EmergencyEvent)
            .filter(
                EmergencyEvent.user_id == checkin.user_id,
                EmergencyEvent.trigger_source == "missed_checkin_escalation",
                EmergencyEvent.notes.like(f"%{marker}%"),
            )
            .first()
        )
        if existing:
            return

        # A missed check-in NEVER automatically creates a confirmed emergency;
        # it logs a consent-based follow-up email notice for trusted contacts.
        event = EmergencyEvent(
            user_id=checkin.user_id,
            trigger_source="missed_checkin_escalation",
            status="test" if checkin.is_test_mode else "active",
            is_test_mode=checkin.is_test_mode,
            notes=(
                f"{marker} Follow-up escalation after unconfirmed check-in '{checkin.label}'. "
                "Missed check-in does not prove an emergency."
            ),
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        EmergencyEscalationService.dispatch_to_consented_contacts(
            db=db,
            user_id=checkin.user_id,
            title=f"Check-in Follow-up: {checkin.label}",
            message=(
                f"Check-in '{checkin.label}' remains unconfirmed after the escalation window. "
                "Please check in with the user by email or in person. Reminder: a missed check-in "
                "does not confirm an emergency."
            ),
            is_test_mode=checkin.is_test_mode,
            emergency_event=event,
            checkin_id=checkin.id,
        )
    except Exception as exc:
        logger.exception("Error in missed check-in escalation %s: %s", checkin_id, exc)
        db.rollback()
    finally:
        db.close()


def schedule_escalation_for_missed_checkin(checkin: SafetyCheckin, delay_minutes: int) -> None:
    """Schedule delayed escalation job using the shared APScheduler instance."""
    if not scheduler.running or checkin.status == "confirmed":
        return

    run_at = datetime.now(timezone.utc) + timedelta(minutes=max(1, delay_minutes))
    scheduler.add_job(
        handle_missed_checkin_escalation,
        trigger=DateTrigger(run_date=run_at),
        args=[checkin.id],
        id=f"checkin_escalation_{checkin.id}",
        replace_existing=True,
        misfire_grace_time=300,
    )


def cancel_escalation_job(checkin_id: int) -> None:
    if not scheduler.running:
        return
    try:
        scheduler.remove_job(f"checkin_escalation_{checkin_id}")
    except Exception:
        pass


def _fire_routine_reminder_job(task_id: int) -> None:
    """Send in-app + email routine reminder when scheduled_time arrives for an incomplete task."""
    db = SessionLocal()
    try:
        task = db.query(RoutineTask).filter(RoutineTask.id == task_id).first()
        if not task or task.is_completed:
            return

        user = db.query(User).filter(User.id == task.user_id).first()
        if not user:
            return

        tz_name = user.profile.timezone if user.profile and user.profile.timezone else "Asia/Kolkata"
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("UTC")
        date_key = datetime.now(tz).date().isoformat()

        create_notification(
            db=db,
            user_id=user.id,
            title=f"Routine Reminder: {task.title}",
            message=task.description or f"Scheduled {task.routine_type} routine task ({task.scheduled_time}).",
            notification_type="reminder",
            is_test=False,
        )
        EmailService.send_routine_reminder_email(db, user, task, date_key=date_key)
    except Exception as exc:
        logger.exception("Error firing routine reminder %s: %s", task_id, exc)
        db.rollback()
    finally:
        db.close()


def schedule_routine_task(task: RoutineTask, tz_name: str = "Asia/Kolkata") -> None:
    if not scheduler.running or not task.scheduled_time or not task.is_recurring:
        return
    try:
        hour_str, min_str = task.scheduled_time.split(":")
        hour, minute = int(hour_str), int(min_str)
        tz = ZoneInfo(tz_name)
    except Exception:
        return

    scheduler.add_job(
        _fire_routine_reminder_job,
        trigger=CronTrigger(hour=hour, minute=minute, timezone=tz),
        args=[task.id],
        id=f"routine_{task.id}",
        replace_existing=True,
        misfire_grace_time=300,
    )


def cancel_routine_task_job(task_id: int) -> None:
    if not scheduler.running:
        return
    try:
        scheduler.remove_job(f"routine_{task_id}")
    except Exception:
        pass


def sync_routine_reminders() -> int:
    db = SessionLocal()
    count = 0
    try:
        tasks = (
            db.query(RoutineTask)
            .filter(RoutineTask.is_recurring.is_(True), RoutineTask.scheduled_time.isnot(None))
            .all()
        )
        for task in tasks:
            tz_name = task.user.profile.timezone if task.user and task.user.profile else "Asia/Kolkata"
            schedule_routine_task(task, tz_name=tz_name)
            count += 1
        return count
    except Exception as exc:
        logger.warning("Could not sync routine reminders on startup: %s", exc)
        return 0
    finally:
        db.close()
