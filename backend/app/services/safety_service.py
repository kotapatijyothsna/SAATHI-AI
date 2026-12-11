"""Safety Check-ins and Trusted Contacts service (consent-based)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from apscheduler.triggers.date import DateTrigger
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.companion import SafetyCheckin, TrustedContact
from backend.app.schemas.safety import (
    SafetyCheckinCreate,
    TrustedContactCreate,
    TrustedContactUpdate,
)
from backend.app.services.notification_service import create_notification, send_optional_resend_email
from backend.app.services.scheduler_service import scheduler

logger = logging.getLogger("saathi.safety")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _fire_safety_checkin_grace_expiry(checkin_id: int) -> None:
    """Fired after scheduled_at + grace_period_minutes if user has not confirmed."""
    db = SessionLocal()
    try:
        checkin = db.query(SafetyCheckin).filter(SafetyCheckin.id == checkin_id).first()
        if not checkin or checkin.status == "confirmed":
            return

        checkin.status = "missed"
        db.commit()

        consented_contacts = (
            db.query(TrustedContact)
            .filter(
                TrustedContact.user_id == checkin.user_id,
                TrustedContact.notify_consent.is_(True),
            )
            .all()
        )
        contact_names = [c.name for c in consented_contacts]

        if contact_names:
            body = (
                f"Hi, we haven't received your confirmation for '{checkin.label}' within the "
                f"{checkin.grace_period_minutes}-minute grace period. "
                f"Trusted contacts with notification consent: {', '.join(contact_names)}. "
                "(Note: A missed check-in does not prove an emergency."
                + (" Simulated test mode — no external alert sent.)" if checkin.is_test_mode else ")")
            )
        else:
            body = (
                f"Hi, we haven't received your confirmation for '{checkin.label}' within the "
                f"{checkin.grace_period_minutes}-minute grace period. "
                "No trusted contacts have notification consent enabled."
                + (" (Simulated test mode)" if checkin.is_test_mode else "")
            )

        create_notification(
            db=db,
            user_id=checkin.user_id,
            title=f"Check-in Missed: {checkin.label}",
            message=body,
            notification_type="safety",
            is_test=checkin.is_test_mode,
        )

        # Only send optional Resend emails to contacts who explicitly granted notify_consent (and never in fake emergency claims)
        email_prefix = "[Simulated Test] " if checkin.is_test_mode else ""
        for contact in consented_contacts:
            if contact.email:
                subject = f"{email_prefix}SAATHI AI Check-in Update: {checkin.label}"
                html = (
                    f"<p>{email_prefix}This is a consent-based SAATHI AI check-in notice.</p>"
                    f"<p>The check-in <strong>{checkin.label}</strong> was not confirmed after its "
                    f"{checkin.grace_period_minutes}-minute grace period.</p>"
                    "<p><em>Reminder: A missed check-in does not prove an emergency.</em></p>"
                )
                send_optional_resend_email(contact.email, subject, html)
    except Exception as exc:
        logger.exception("Error processing safety check-in %s: %s", checkin_id, exc)
        db.rollback()
    finally:
        db.close()


def schedule_safety_checkin(checkin: SafetyCheckin) -> None:
    if not scheduler.running or checkin.status in ("confirmed", "missed"):
        return

    job_id = f"safety_checkin_{checkin.id}"
    deadline = _ensure_utc(checkin.scheduled_at) + timedelta(minutes=checkin.grace_period_minutes)
    now = datetime.now(timezone.utc)
    if checkin.is_test_mode and deadline <= now:
        deadline = now + timedelta(seconds=3)
    elif deadline <= now:
        deadline = now + timedelta(seconds=2)

    scheduler.add_job(
        _fire_safety_checkin_grace_expiry,
        trigger=DateTrigger(run_date=deadline),
        args=[checkin.id],
        id=job_id,
        replace_existing=True,
        misfire_grace_time=300,
    )


def cancel_safety_checkin_job(checkin_id: int) -> None:
    if not scheduler.running:
        return
    try:
        scheduler.remove_job(f"safety_checkin_{checkin_id}")
    except Exception:
        pass


def list_checkins(db: Session, user_id: int) -> list[SafetyCheckin]:
    return (
        db.query(SafetyCheckin)
        .filter(SafetyCheckin.user_id == user_id)
        .order_by(SafetyCheckin.scheduled_at.desc(), SafetyCheckin.id.desc())
        .all()
    )


def get_checkin(db: Session, user_id: int, checkin_id: int) -> Optional[SafetyCheckin]:
    return (
        db.query(SafetyCheckin)
        .filter(SafetyCheckin.id == checkin_id, SafetyCheckin.user_id == user_id)
        .first()
    )


def create_checkin(db: Session, user_id: int, data: SafetyCheckinCreate) -> SafetyCheckin:
    checkin = SafetyCheckin(
        user_id=user_id,
        label=data.label.strip(),
        scheduled_at=_ensure_utc(data.scheduled_at),
        grace_period_minutes=data.grace_period_minutes,
        status="test" if data.is_test_mode else "pending",
        is_test_mode=data.is_test_mode,
        notes=data.notes.strip() if data.notes else None,
    )
    db.add(checkin)
    db.commit()
    db.refresh(checkin)

    if data.is_test_mode:
        create_notification(
            db=db,
            user_id=user_id,
            title=f"Check-in Scheduled: {checkin.label}",
            message=(
                f"Your check-in is scheduled with a {checkin.grace_period_minutes}-minute grace period. "
                "Tap 'Confirm I'm Safe' before then, or click 'Simulate Alert' to preview the check-in notification."
            ),
            notification_type="safety",
            is_test=True,
        )

    schedule_safety_checkin(checkin)
    return checkin


def confirm_checkin(db: Session, checkin: SafetyCheckin) -> SafetyCheckin:
    checkin.status = "confirmed"
    checkin.confirmed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(checkin)
    cancel_safety_checkin_job(checkin.id)
    return checkin


def trigger_test_notification(db: Session, user_id: int, checkin: SafetyCheckin) -> SafetyCheckin:
    """Immediately emit a clearly labeled TEST MODE simulated check-in notification."""
    consented = (
        db.query(TrustedContact)
        .filter(TrustedContact.user_id == user_id, TrustedContact.notify_consent.is_(True))
        .all()
    )
    names = ", ".join(c.name for c in consented) if consented else "none (no contacts have consent enabled)"
    create_notification(
        db=db,
        user_id=user_id,
        title=f"Are you okay? — {checkin.label}",
        message=(
            f"Please confirm your '{checkin.label}' check-in. "
            f"Consented contacts ready for follow-up: {names}. "
            "(Simulated test notification — no emergency services contacted.)"
        ),
        notification_type="safety",
        is_test=True,
    )
    return checkin


def list_trusted_contacts(db: Session, user_id: int) -> list[TrustedContact]:
    return (
        db.query(TrustedContact)
        .filter(TrustedContact.user_id == user_id)
        .order_by(TrustedContact.is_primary.desc(), TrustedContact.id.asc())
        .all()
    )


def get_trusted_contact(db: Session, user_id: int, contact_id: int) -> Optional[TrustedContact]:
    return (
        db.query(TrustedContact)
        .filter(TrustedContact.id == contact_id, TrustedContact.user_id == user_id)
        .first()
    )


def create_trusted_contact(db: Session, user_id: int, data: TrustedContactCreate) -> TrustedContact:
    contact = TrustedContact(
        user_id=user_id,
        name=data.name.strip(),
        relationship_label=data.relationship_label.strip() if data.relationship_label else None,
        phone=data.phone.strip() if data.phone else None,
        email=str(data.email).strip().lower() if data.email else None,
        notify_consent=data.notify_consent,
        is_primary=data.is_primary,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def update_trusted_contact(db: Session, contact: TrustedContact, data: TrustedContactUpdate) -> TrustedContact:
    updates = data.model_dump(exclude_unset=True)
    if "email" in updates and updates["email"] is not None:
        updates["email"] = str(updates["email"]).strip().lower()
    for key, value in updates.items():
        setattr(contact, key, value)
    db.commit()
    db.refresh(contact)
    return contact


def delete_trusted_contact(db: Session, contact: TrustedContact) -> None:
    db.delete(contact)
    db.commit()
