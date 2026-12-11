"""Safety Check-ins and Trusted Contacts service (consent-based)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from apscheduler.triggers.date import DateTrigger
from sqlalchemy.orm import Session

from backend.app.database import SessionLocal
from backend.app.models.companion import SafetyCheckin, TrustedContact
from backend.app.models.user import User
from backend.app.schemas.safety import (
    SafetyCheckinCreate,
    TrustedContactCreate,
    TrustedContactUpdate,
)
from backend.app.services import CheckInScheduler, DeliveryStatusService, EmailService, audit_service
from backend.app.services.notification_service import create_notification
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

        user = db.query(User).filter(User.id == checkin.user_id).first()
        if user and user.profile:
            paused_until = user.profile.safety_paused_until
            is_paused = bool(user.profile.safety_paused) and (
                paused_until is None or _ensure_utc(paused_until) > datetime.now(timezone.utc)
            )
            if is_paused or not user.profile.monitoring_enabled:
                checkin.status = "confirmed"
                checkin.notes = (checkin.notes or "") + " [Skipped escalation: check-in monitoring paused/away]"
                db.commit()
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

        # Record delivery status and send email ONLY to contacts who granted notify_consent (never in test mode)
        email_enabled = bool(user and user.profile and user.profile.notifications_enabled)

        if checkin.is_test_mode:
            DeliveryStatusService.record_delivery(
                db=db,
                user_id=checkin.user_id,
                contact_name=", ".join(contact_names) if contact_names else "In-App Alert",
                channel="email" if contact_names else "in_app",
                delivery_state="simulated_test",
                detail="Simulated test mode check-in missed; no external email sent.",
                checkin_id=checkin.id,
            )
        elif not email_enabled:
            DeliveryStatusService.record_delivery(
                db=db,
                user_id=checkin.user_id,
                contact_name=", ".join(contact_names) if contact_names else "In-App Alert",
                channel="email",
                delivery_state="failed",
                detail="Email notifications disabled by user.",
                checkin_id=checkin.id,
            )
        else:
            for contact in consented_contacts:
                if DeliveryStatusService.has_duplicate_delivery(
                    db=db,
                    user_id=checkin.user_id,
                    contact_name=contact.name,
                    checkin_id=checkin.id,
                ):
                    continue
                if not contact.email:
                    DeliveryStatusService.record_delivery(
                        db=db,
                        user_id=checkin.user_id,
                        contact_name=contact.name,
                        channel="email",
                        delivery_state="failed",
                        detail="No email address on file for trusted contact.",
                        checkin_id=checkin.id,
                        trusted_contact_id=contact.id,
                    )
                    continue
                subject = f"SAATHI AI Check-in Update: {checkin.label}"
                text_body = (
                    f"Hello {contact.name},\n\n"
                    f"This is a consent-based SAATHI AI check-in notice.\n"
                    f"The check-in '{checkin.label}' was not confirmed within its "
                    f"{checkin.grace_period_minutes}-minute grace period.\n"
                    "Reminder: A missed check-in does NOT prove an emergency.\n"
                )
                html_body = (
                    f"<p>Hello <strong>{contact.name}</strong>,</p>"
                    f"<p>This is a consent-based SAATHI AI check-in notice.</p>"
                    f"<p>The check-in <strong>{checkin.label}</strong> was not confirmed after its "
                    f"{checkin.grace_period_minutes}-minute grace period.</p>"
                    "<p><em>Reminder: A missed check-in does not prove an emergency.</em></p>"
                )
                ok, detail = EmailService.send_email(contact.email, subject, text_body, html_body)
                DeliveryStatusService.record_delivery(
                    db=db,
                    user_id=checkin.user_id,
                    contact_name=contact.name,
                    channel="email",
                    delivery_state="delivered" if ok else "failed",
                    detail=detail,
                    checkin_id=checkin.id,
                    trusted_contact_id=contact.id,
                )

        # Optional consent-based escalation when user enabled emergency_escalation_enabled
        if user and user.profile and user.profile.emergency_escalation_enabled:
            CheckInScheduler.schedule_escalation_for_missed_checkin(
                checkin,
                delay_minutes=user.profile.escalation_delay_minutes,
            )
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
    audit_service.record_audit(
        db=db,
        owner_user_id=user_id,
        actor_user_id=user_id,
        actor_name="User",
        actor_role="user",
        action="requested",
        object_type="safety_checkin",
        object_id=checkin.id,
        reason=f"Scheduled check-in '{checkin.label}'",
    )
    return checkin


def confirm_checkin(db: Session, checkin: SafetyCheckin) -> SafetyCheckin:
    checkin.status = "confirmed"
    checkin.confirmed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(checkin)
    cancel_safety_checkin_job(checkin.id)
    CheckInScheduler.cancel_escalation_job(checkin.id)
    audit_service.record_audit(
        db=db,
        owner_user_id=checkin.user_id,
        actor_user_id=checkin.user_id,
        actor_name="User",
        actor_role="user",
        action="completed",
        object_type="safety_checkin",
        object_id=checkin.id,
        reason=f"Confirmed safety check-in '{checkin.label}' (I am okay)",
    )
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
        .order_by(TrustedContact.escalation_order.asc(), TrustedContact.is_primary.desc(), TrustedContact.id.asc())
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
        preferred_channels=data.preferred_channels,
        notify_consent=data.notify_consent,
        is_primary=data.is_primary,
        escalation_order=data.escalation_order,
        availability_preferences=data.availability_preferences.strip() if data.availability_preferences else None,
        is_available=data.is_available,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


def update_trusted_contact(db: Session, contact: TrustedContact, data: TrustedContactUpdate) -> TrustedContact:
    updates = data.model_dump(exclude_unset=True)
    if "email" in updates:
        if updates["email"] is not None:
            new_email = str(updates["email"]).strip().lower()
            if new_email != (contact.email or ""):
                contact.email_verified = False
            updates["email"] = new_email
        else:
            contact.email_verified = False
    if "phone" in updates and updates["phone"] != contact.phone:
        contact.phone_verified = False
    for key, value in updates.items():
        setattr(contact, key, value)
    db.commit()
    db.refresh(contact)
    return contact


def verify_trusted_contact_details(db: Session, contact: TrustedContact) -> TrustedContact:
    """Validate syntax & format of email and mobile number and update verification flags."""
    from backend.app.services.WhatsAppService import is_valid_phone_number

    contact.email_verified = bool(contact.email and "@" in contact.email and "." in contact.email.split("@", 1)[1])
    contact.phone_verified = bool(is_valid_phone_number(contact.phone))
    db.commit()
    db.refresh(contact)
    return contact


def delete_trusted_contact(db: Session, contact: TrustedContact) -> None:
    db.delete(contact)
    db.commit()
