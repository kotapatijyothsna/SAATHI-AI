"""EmailService: automatic email notifications via SMTP (e.g. Gmail) or the official Resend Python SDK."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Optional

import resend
from resend.exceptions import ResendError
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models.companion import DeliveryStatus
from backend.app.models.reminder import Reminder
from backend.app.models.routine import RoutineTask
from backend.app.models.user import User
from backend.app.services import DeliveryStatusService
from backend.app.services.notification_service import create_notification

logger = logging.getLogger("saathi.email")


def _extract_email_id(response: object) -> Optional[str]:
    if isinstance(response, dict):
        val = response.get("id")
        return str(val) if val else None
    val = getattr(response, "id", None)
    return str(val) if val else None


def verify_sender_domain_with_resend() -> tuple[bool, str]:
    """Check whether EMAIL_FROM uses an authorized Resend sender identity or verified domain."""
    settings = get_settings()
    sender_ok, mode, notice = settings.validate_sender_identity()
    if not sender_ok:
        return False, notice

    if mode == "onboarding_test":
        return True, notice

    if not settings.is_resend_key_configured():
        return False, "RESEND_API_KEY is not configured in backend/.env."

    domain = settings.sender_domain()
    try:
        resend.api_key = settings.RESEND_API_KEY.strip()
        resp = resend.Domains.list()
        domains = resp.get("data", []) if isinstance(resp, dict) else getattr(resp, "data", [])
        for item in domains or []:
            name = (item.get("name") if isinstance(item, dict) else getattr(item, "name", "")) or ""
            status_val = (
                item.get("status") if isinstance(item, dict) else getattr(item, "status", "")
            ) or ""
            if name.lower() == domain:
                if status_val.lower() == "verified":
                    return True, f"Verified Resend sender domain: {domain}"
                return (
                    False,
                    f"Resend domain '{domain}' exists with status '{status_val}'. Verify its DNS records in Resend or use SAATHI AI <onboarding@resend.dev>.",
                )
        return (
            False,
            f"Sender domain '{domain}' is not registered/verified in your Resend account. Verify it at https://resend.com/domains or set EMAIL_FROM=SAATHI AI <onboarding@resend.dev>.",
        )
    except ResendError as exc:
        # Sending-only API keys cannot call Domains.list(); return inconclusive so Emails.send handles enforcement.
        return True, f"Domain lookup skipped ({exc.message}); Resend API will enforce sender verification on send."
    except Exception as exc:
        return True, f"Domain lookup unavailable ({exc}); Resend API will enforce sender verification on send."


def _send_via_smtp(recipient: str, subject: str, text_body: str, html_body: Optional[str]) -> tuple[bool, str]:
    settings = get_settings()
    user = settings.SMTP_USER.strip()
    msg = EmailMessage()
    msg["From"] = formataddr((settings.SMTP_FROM_NAME or "SAATHI AI", user))
    msg["To"] = recipient
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain=user.split("@", 1)[-1] if "@" in user else None)
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    try:
        port = int(settings.SMTP_PORT)
        context = ssl.create_default_context()
        if port == 465:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, port, timeout=20, context=context)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, port, timeout=20)
            server.starttls(context=context)
        with server:
            server.login(user, settings.SMTP_PASSWORD.strip().replace(" ", ""))
            refused = server.send_message(msg)
        if refused:
            return False, f"Mail server refused the recipient: {refused}"
        logger.info("Email accepted by SMTP server for %s (subject=%s)", recipient, subject)
        return True, f"Accepted by mail server {settings.SMTP_HOST} (id: {msg['Message-ID']})"
    except smtplib.SMTPAuthenticationError:
        return False, (
            "Email login failed. For Gmail, set SMTP_PASSWORD to a 16-letter App Password "
            "(https://myaccount.google.com/apppasswords), not your normal password."
        )
    except Exception as exc:
        logger.warning("SMTP delivery failed for %s: %s", recipient, exc)
        return False, f"Email could not be sent: {exc}"


def send_email(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
) -> tuple[bool, str]:
    """Send an email via SMTP (preferred when configured) or the official Resend Python SDK.

    Returns `(success, status_detail)`. Only returns `True` when the mail server / Resend API
    accepted the message. Acceptance is not proof a person read it; acknowledgement is tracked separately.
    """
    settings = get_settings()
    recipient = (to_email or "").strip()
    if not recipient or "@" not in recipient:
        return False, "Invalid recipient email address."

    if settings.is_smtp_configured():
        return _send_via_smtp(recipient, subject, text_body, html_body)

    if not settings.is_resend_key_configured():
        return (
            False,
            "Email is not set up yet. Add SMTP_USER and SMTP_PASSWORD (Gmail App Password) "
            "or RESEND_API_KEY to backend/.env, then restart the backend.",
        )

    sender_ok, _, sender_notice = settings.validate_sender_identity()
    if not sender_ok:
        return False, sender_notice

    sender = settings.EMAIL_FROM.strip()
    params: resend.Emails.SendParams = {
        "from": sender,
        "to": [recipient],
        "subject": subject,
        "text": text_body,
    }
    if html_body:
        params["html"] = html_body

    try:
        resend.api_key = settings.RESEND_API_KEY.strip()
        response = resend.Emails.send(params)
        email_id = _extract_email_id(response)
        if not email_id:
            logger.warning("Resend API returned no email ID for %s: %r", recipient, response)
            return False, "Resend API did not return a message ID; delivery could not be confirmed."
        logger.info("Email accepted by Resend for %s (id=%s, subject=%s)", recipient, email_id, subject)
        return True, f"Accepted by Resend API (id: {email_id})"
    except ResendError as exc:
        hint = f" {exc.suggested_action}".strip() if getattr(exc, "suggested_action", "") else ""
        detail = f"Resend API error ({exc.code}): {exc.message}{(' — ' + hint) if hint else ''}"
        logger.warning("Resend delivery failed for %s: %s", recipient, detail)
        return False, detail
    except Exception as exc:
        logger.warning("Resend request error for %s: %s", recipient, exc)
        return False, f"Resend request failed: {exc}"


def send_test_email(
    db: Session,
    user: User,
    recipient_email: str,
    recipient_name: Optional[str] = None,
) -> tuple[bool, str, DeliveryStatus]:
    """Send a clearly labeled test email via Resend and record its real DeliveryStatus."""
    target_name = (recipient_name or recipient_email).strip()
    subject = "SAATHI AI – Test Email Notification"
    text_body = (
        f"Hello {target_name},\n\n"
        f"This is a safe Test Email from SAATHI AI for {user.full_name}.\n"
        "Your Resend API email notification pipeline is working.\n\n"
        "— SAATHI AI"
    )
    html_body = (
        f"<p>Hello <strong>{target_name}</strong>,</p>"
        f"<p>This is a safe <strong>Test Email</strong> from SAATHI AI for {user.full_name}.</p>"
        "<p>Your Resend API email notification pipeline is working.</p>"
    )

    ok, detail = send_email(recipient_email, subject, text_body, html_body)
    state = "delivered" if ok else "failed"

    status_row = DeliveryStatusService.record_delivery(
        db=db,
        user_id=user.id,
        contact_name=target_name,
        channel="email",
        delivery_state=state,
        detail=f"Test email to {recipient_email}: {detail}",
    )

    create_notification(
        db=db,
        user_id=user.id,
        title=f"Test Email {'Sent' if ok else 'Failed'}: {recipient_email}",
        message=detail,
        notification_type="system",
        is_test=True,
    )
    return ok, detail, status_row


def send_reminder_email(db: Session, user: User, reminder: Reminder) -> Optional[DeliveryStatus]:
    """Send an automatic Resend email for a due appointment or reminder (if enabled & configured)."""
    if not user.profile or not user.profile.notifications_enabled:
        return None
    settings = get_settings()
    if not settings.is_email_configured():
        return None

    dedupe_marker = f"reminder:{reminder.id}"
    if DeliveryStatusService.has_duplicate_delivery(
        db=db,
        user_id=user.id,
        contact_name=user.full_name,
        detail_prefix=dedupe_marker,
        within_minutes=10,
    ):
        return None

    category_label = (
        "Appointment Reminder"
        if reminder.category == "appointment"
        else f"{reminder.category.title()} Reminder"
    )
    subject = f"SAATHI AI {category_label}: {reminder.title}"
    text_body = (
        f"Hello {user.full_name},\n\n"
        f"This is your scheduled {category_label.lower()}: {reminder.title}\n"
        + (f"Notes: {reminder.description}\n" if reminder.description else "")
        + "\n— SAATHI AI"
    )
    ok, detail = send_email(user.email, subject, text_body)
    return DeliveryStatusService.record_delivery(
        db=db,
        user_id=user.id,
        contact_name=user.full_name,
        channel="email",
        delivery_state="delivered" if ok else "failed",
        detail=f"{dedupe_marker} | {detail}",
    )


def send_routine_reminder_email(
    db: Session,
    user: User,
    task: RoutineTask,
    date_key: str,
) -> Optional[DeliveryStatus]:
    """Send an automatic Resend email for a scheduled routine task, preventing same-day duplicates."""
    if not user.profile or not user.profile.notifications_enabled:
        return None
    settings = get_settings()
    if not settings.is_email_configured():
        return None

    dedupe_marker = f"routine:{task.id}:{date_key}"
    if DeliveryStatusService.has_duplicate_delivery(
        db=db,
        user_id=user.id,
        contact_name=user.full_name,
        detail_prefix=dedupe_marker,
        within_minutes=60 * 12,
    ):
        return None

    subject = f"SAATHI AI Routine Reminder ({task.routine_type.title()}): {task.title}"
    text_body = (
        f"Hello {user.full_name},\n\n"
        f"Time for your {task.routine_type} routine task: {task.title}"
        + (f" (scheduled at {task.scheduled_time})" if task.scheduled_time else "")
        + (f"\nNotes: {task.description}" if task.description else "")
        + "\n\n— SAATHI AI"
    )
    ok, detail = send_email(user.email, subject, text_body)
    return DeliveryStatusService.record_delivery(
        db=db,
        user_id=user.id,
        contact_name=user.full_name,
        channel="email",
        delivery_state="delivered" if ok else "failed",
        detail=f"{dedupe_marker} | {detail}",
    )
