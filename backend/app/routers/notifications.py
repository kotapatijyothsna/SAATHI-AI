"""In-app notifications, Sound Preferences, and Resend/WhatsApp status endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.notification import Notification, NotificationPreferences
from backend.app.models.user import User, UserProfile
from backend.app.schemas.notification import (
    EmailSettingsUpdate,
    EmailStatusResponse,
    NotificationOut,
    NotificationPreferencesOut,
    NotificationPreferencesUpdate,
    TestEmailRequest,
    TestEmailResponse,
)
from backend.app.schemas.safety import DeliveryStatusOut
from backend.app.services import DeliveryStatusService, EmailService

router = APIRouter(prefix="/api/notifications", tags=["Notifications & Email"])


@router.get("", response_model=list[NotificationOut])
def get_notifications(
    unread_only: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.created_at.desc()).limit(50).all()
    return [NotificationOut.model_validate(r) for r in rows]


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    row.is_read = True
    db.commit()
    db.refresh(row)
    return NotificationOut.model_validate(row)


@router.get("/email-status", response_model=EmailStatusResponse)
def get_email_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    _, domain_mode, sender_notice = settings.validate_sender_identity()
    deliveries = [
        d
        for d in DeliveryStatusService.list_delivery_statuses(db, current_user.id, limit=25)
        if d.channel in ("email", "whatsapp")
    ]
    return EmailStatusResponse(
        email_configured=settings.is_email_configured(),
        email_provider=settings.email_provider(),
        whatsapp_configured=settings.is_whatsapp_configured(),
        sender_email=(settings.SMTP_USER.strip() if settings.is_smtp_configured() else (settings.EMAIL_FROM or "").strip()) or None,
        sender_domain_mode="smtp" if settings.is_smtp_configured() else domain_mode,
        sender_notice=(
            f"Sending through {settings.SMTP_HOST} as {settings.SMTP_USER.strip()}."
            if settings.is_smtp_configured()
            else sender_notice
        ),
        notifications_enabled=bool(
            current_user.profile.notifications_enabled if current_user.profile else True
        ),
        recent_deliveries=[DeliveryStatusOut.model_validate(d) for d in deliveries],
    )


def _get_or_create_prefs(db: Session, user_id: int) -> NotificationPreferences:
    prefs = (
        db.query(NotificationPreferences)
        .filter(NotificationPreferences.user_id == user_id)
        .first()
    )
    if prefs is None:
        prefs = NotificationPreferences(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.get("/preferences", response_model=NotificationPreferencesOut)
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = _get_or_create_prefs(db, current_user.id)
    return NotificationPreferencesOut.model_validate(prefs)


@router.put("/preferences", response_model=NotificationPreferencesOut)
def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = _get_or_create_prefs(db, current_user.id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(prefs, k, v)
    db.commit()
    db.refresh(prefs)
    return NotificationPreferencesOut.model_validate(prefs)


@router.patch("/settings", response_model=EmailStatusResponse)
def update_email_settings(
    payload: EmailSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id, notifications_enabled=payload.notifications_enabled)
        db.add(profile)
    else:
        profile.notifications_enabled = payload.notifications_enabled
    db.commit()
    db.refresh(current_user)
    return get_email_status(current_user=current_user, db=db)


@router.post("/test-email", response_model=TestEmailResponse)
def send_test_email_endpoint(
    payload: TestEmailRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipient = str(payload.recipient_email or current_user.email)
    recipient_name = payload.recipient_name or (
        current_user.full_name if recipient == current_user.email else recipient
    )
    ok, detail, delivery_row = EmailService.send_test_email(
        db=db,
        user=current_user,
        recipient_email=recipient,
        recipient_name=recipient_name,
    )
    return TestEmailResponse(
        success=ok,
        delivery_state=delivery_row.delivery_state,
        message=detail,
        delivery_status=DeliveryStatusOut.model_validate(delivery_row),
    )
