"""Notification service supporting in-app alerts and optional Resend emails."""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.models.notification import Notification

logger = logging.getLogger("saathi.notifications")


def create_notification(
    db: Session,
    user_id: int,
    title: str,
    message: str,
    notification_type: str = "system",
    is_test: bool = False,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title.strip(),
        message=message.strip(),
        notification_type=notification_type,
        is_read=False,
        is_test=is_test,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def send_optional_resend_email(to_email: str, subject: str, html_body: str) -> tuple[bool, Optional[str]]:
    """Send an email via Resend ONLY when RESEND_API_KEY is configured."""
    settings = get_settings()
    if not settings.is_resend_configured():
        return False, "RESEND_API_KEY not configured (email skipped)."

    try:
        import resend

        resend.api_key = settings.RESEND_API_KEY.strip()
        resend.Emails.send(
            {
                "from": settings.RESEND_FROM_EMAIL,
                "to": [to_email],
                "subject": subject,
                "html": html_body,
            }
        )
        return True, None
    except Exception as exc:
        logger.warning("Resend email delivery skipped/failed: %s", exc)
        return False, str(exc)
