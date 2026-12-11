"""Medication Notes & APScheduler Reminder service (strictly user-entered dosage/instructions)."""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from apscheduler.triggers.date import DateTrigger
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.medication import Medication, MedicationReminder
from backend.app.models.user import User
from backend.app.schemas.medication import MedicationCreate, MedicationUpdate
from backend.app.services import EmailService
from backend.app.services.notification_service import create_notification
from backend.app.services.scheduler_service import scheduler

logger = logging.getLogger("saathi.medications")

DOSAGE_CHANGE_SAFETY_NOTICE = (
    "Dosage or instructions were updated strictly as entered by you. "
    "SAATHI AI never calculates or prescribes doses — always follow your healthcare professional's instructions."
)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_tz(tz_name: Optional[str]) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name or "Asia/Kolkata")
    except Exception:
        return ZoneInfo("UTC")


def _parse_hhmm(time_str: str) -> tuple[int, int]:
    parts = time_str.strip().split(":")
    hh = max(0, min(23, int(parts[0])))
    mm = max(0, min(59, int(parts[1])))
    return hh, mm


def _compute_next_scheduled_utc(med: Medication, tz_name: str, after_utc: Optional[datetime] = None) -> Optional[datetime]:
    if not med.is_active or med.frequency == "as_needed":
        return None
    tz = _get_tz(tz_name)
    now_local = (after_utc or datetime.now(timezone.utc)).astimezone(tz)
    hh, mm = _parse_hhmm(med.scheduled_time)

    # Multi-dose spacing within user-specified start time
    step_hours = {
        "once_daily": 24,
        "twice_daily": 12,
        "three_times_daily": 8,
        "weekly": 24 * 7,
    }.get(med.frequency, 24)

    candidate_date = max(med.start_date, now_local.date())
    candidate_local = datetime.combine(candidate_date, time(hh, mm), tzinfo=tz)

    while candidate_local <= now_local:
        candidate_local += timedelta(hours=step_hours)

    if med.end_date and candidate_local.date() > med.end_date:
        return None

    return candidate_local.astimezone(timezone.utc)


def _fire_medication_reminder_job(med_rem_id: int) -> None:
    db = SessionLocal()
    try:
        rem = db.query(MedicationReminder).filter(MedicationReminder.id == med_rem_id).first()
        if not rem or rem.status == "completed" or rem.notified:
            return
        med = db.query(Medication).filter(Medication.id == rem.medication_id).first()
        if not med or not med.is_active:
            return

        create_notification(
            db=db,
            user_id=rem.user_id,
            title=f"Medication Reminder: {med.name} ({med.tablets_per_dose} tablet{'s' if med.tablets_per_dose != 1 else ''})",
            message=(
                f"Scheduled dose for {med.name}: {med.tablets_per_dose} tablet(s) at {med.scheduled_time}. "
                f"Instructions: {med.dosage_instructions}"
            ),
            notification_type="medication",
            is_test=False,
        )

        user = db.query(User).filter(User.id == rem.user_id).first()
        if user and user.profile and user.profile.notifications_enabled:
            subject = f"SAATHI AI Medication Reminder: {med.name} ({med.tablets_per_dose} tablet(s))"
            body = (
                f"Hello {user.full_name},\n\n"
                f"Medication: {med.name}\n"
                f"Tablets per dose (user-entered): {med.tablets_per_dose}\n"
                f"Scheduled time: {med.scheduled_time}\n"
                f"Instructions: {med.dosage_instructions}\n\n"
                "Note: Follow only your healthcare professional's instructions.\n— SAATHI AI"
            )
            EmailService.send_email(user.email, subject, body)

        rem.notified = True
        db.commit()
    except Exception as exc:
        logger.exception("Error firing medication reminder %s: %s", med_rem_id, exc)
        db.rollback()
    finally:
        db.close()


def schedule_medication_reminder_job(rem: MedicationReminder) -> Optional[str]:
    if not scheduler.running or rem.status == "completed":
        return None
    run_dt = rem.scheduled_at
    if run_dt.tzinfo is None:
        run_dt = run_dt.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    if run_dt <= now:
        if not rem.notified:
            run_dt = now + timedelta(seconds=2)
        else:
            return None

    job_id = f"med_rem_{rem.id}"
    scheduler.add_job(
        _fire_medication_reminder_job,
        trigger=DateTrigger(run_date=run_dt),
        args=[rem.id],
        id=job_id,
        replace_existing=True,
        misfire_grace_time=300,
    )
    rem.scheduler_job_id = job_id
    return job_id


def cancel_medication_reminder_job(rem_id: int) -> None:
    if not scheduler.running:
        return
    try:
        scheduler.remove_job(f"med_rem_{rem_id}")
    except Exception:
        pass


def _create_next_pending_reminder(db: Session, med: Medication, user: User, after_utc: Optional[datetime] = None) -> Optional[MedicationReminder]:
    tz_name = user.profile.timezone if user.profile and user.profile.timezone else "Asia/Kolkata"
    next_utc = _compute_next_scheduled_utc(med, tz_name, after_utc=after_utc)
    if next_utc is None:
        return None
    rem = MedicationReminder(
        user_id=user.id,
        medication_id=med.id,
        scheduled_at=next_utc,
        status="pending",
        notified=False,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    job_id = schedule_medication_reminder_job(rem)
    if job_id:
        db.commit()
    return rem


def list_medications(db: Session, user_id: int) -> list[Medication]:
    return (
        db.query(Medication)
        .filter(Medication.user_id == user_id)
        .order_by(Medication.is_active.desc(), Medication.scheduled_time.asc(), Medication.id.desc())
        .all()
    )


def get_medication(db: Session, user_id: int, med_id: int) -> Optional[Medication]:
    return db.query(Medication).filter(Medication.id == med_id, Medication.user_id == user_id).first()


def create_medication(db: Session, user: User, data: MedicationCreate) -> Medication:
    med = Medication(
        user_id=user.id,
        name=data.name.strip(),
        tablets_per_dose=data.tablets_per_dose,
        dosage_instructions=data.dosage_instructions.strip(),
        scheduled_time=data.scheduled_time.strip(),
        frequency=data.frequency,
        start_date=data.start_date,
        end_date=data.end_date,
        notes=data.notes.strip() if data.notes else None,
        is_active=True,
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    _create_next_pending_reminder(db, med, user)
    return med


def update_medication(db: Session, user: User, med: Medication, data: MedicationUpdate) -> tuple[Medication, Optional[str]]:
    updates = data.model_dump(exclude_unset=True)
    dosage_changed = (
        ("tablets_per_dose" in updates and updates["tablets_per_dose"] != med.tablets_per_dose)
        or ("dosage_instructions" in updates and updates["dosage_instructions"] != med.dosage_instructions)
    )
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(med, k, v)
    db.commit()
    db.refresh(med)

    # Refresh pending reminders for this medication
    pending = (
        db.query(MedicationReminder)
        .filter(MedicationReminder.medication_id == med.id, MedicationReminder.status == "pending")
        .all()
    )
    for rem in pending:
        cancel_medication_reminder_job(rem.id)
        db.delete(rem)
    db.commit()

    if med.is_active:
        _create_next_pending_reminder(db, med, user)

    return med, (DOSAGE_CHANGE_SAFETY_NOTICE if dosage_changed else None)


def delete_medication(db: Session, med: Medication) -> None:
    for rem in med.reminders:
        cancel_medication_reminder_job(rem.id)
    db.delete(med)
    db.commit()


def list_medication_reminders(
    db: Session,
    user_id: int,
    status_filter: str = "all",
    limit: int = 50,
) -> list[MedicationReminder]:
    query = db.query(MedicationReminder).filter(MedicationReminder.user_id == user_id)
    if status_filter == "upcoming":
        query = query.filter(MedicationReminder.status == "pending")
    elif status_filter == "completed":
        query = query.filter(MedicationReminder.status == "completed")
    return query.order_by(MedicationReminder.scheduled_at.asc(), MedicationReminder.id.desc()).limit(limit).all()


def complete_medication_reminder(
    db: Session,
    user: User,
    rem_id: int,
) -> Optional[MedicationReminder]:
    rem = (
        db.query(MedicationReminder)
        .filter(MedicationReminder.id == rem_id, MedicationReminder.user_id == user.id)
        .first()
    )
    if not rem:
        return None
    rem.status = "completed"
    rem.completed_at = datetime.now(timezone.utc)
    cancel_medication_reminder_job(rem.id)
    db.commit()
    db.refresh(rem)

    med = get_medication(db, user.id, rem.medication_id)
    if med and med.is_active:
        sched_utc = _ensure_utc(rem.scheduled_at)
        _create_next_pending_reminder(db, med, user, after_utc=max(datetime.now(timezone.utc), sched_utc))

    return rem


def sync_medication_reminders_from_db() -> int:
    db = SessionLocal()
    count = 0
    try:
        pending = (
            db.query(MedicationReminder)
            .filter(MedicationReminder.status == "pending", MedicationReminder.notified.is_(False))
            .all()
        )
        for rem in pending:
            if schedule_medication_reminder_job(rem):
                count += 1
        db.commit()
        return count
    except Exception as exc:
        logger.warning("Could not sync medication reminders on startup: %s", exc)
        db.rollback()
        return 0
    finally:
        db.close()
