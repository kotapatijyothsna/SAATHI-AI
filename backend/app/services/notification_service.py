"""In-app notification service."""

from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app.models.notification import Notification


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
