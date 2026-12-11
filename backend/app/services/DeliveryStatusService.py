"""DeliveryStatusService: tracks email/whatsapp/in-app delivery separately from human acknowledgement."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.companion import DeliveryStatus


def has_duplicate_delivery(
    db: Session,
    user_id: int,
    contact_name: str,
    channel: Optional[str] = None,
    emergency_event_id: Optional[int] = None,
    checkin_id: Optional[int] = None,
    detail_prefix: Optional[str] = None,
    within_minutes: int = 10,
) -> bool:
    """Prevent duplicate notifications per contact + channel within the same event/check-in window."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=within_minutes)
    query = db.query(DeliveryStatus).filter(
        DeliveryStatus.user_id == user_id,
        DeliveryStatus.contact_name == contact_name.strip(),
        DeliveryStatus.created_at >= cutoff,
    )
    if channel is not None:
        query = query.filter(DeliveryStatus.channel == channel)
    if emergency_event_id is not None:
        query = query.filter(DeliveryStatus.emergency_event_id == emergency_event_id)
    if checkin_id is not None:
        query = query.filter(DeliveryStatus.checkin_id == checkin_id)
    if detail_prefix:
        query = query.filter(DeliveryStatus.detail.like(f"{detail_prefix}%"))
    return query.first() is not None


def record_delivery(
    db: Session,
    user_id: int,
    contact_name: str,
    channel: str,
    delivery_state: str,
    detail: Optional[str] = None,
    emergency_event_id: Optional[int] = None,
    checkin_id: Optional[int] = None,
    trusted_contact_id: Optional[int] = None,
    recipient_address: Optional[str] = None,
) -> DeliveryStatus:
    """Create a DeliveryStatus row; human acknowledgement starts False."""
    safe_channel = channel if channel in ("email", "whatsapp", "in_app") else "email"
    entry = DeliveryStatus(
        user_id=user_id,
        emergency_event_id=emergency_event_id,
        checkin_id=checkin_id,
        trusted_contact_id=trusted_contact_id,
        contact_name=contact_name.strip(),
        recipient_address=recipient_address,
        channel=safe_channel,
        delivery_state=delivery_state,
        acknowledged=False,
        detail=detail,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_delivery_statuses(db: Session, user_id: int, limit: int = 40) -> list[DeliveryStatus]:
    return (
        db.query(DeliveryStatus)
        .filter(DeliveryStatus.user_id == user_id)
        .order_by(DeliveryStatus.created_at.desc(), DeliveryStatus.id.desc())
        .limit(limit)
        .all()
    )


def get_delivery_status(db: Session, user_id: int, status_id: int) -> Optional[DeliveryStatus]:
    return (
        db.query(DeliveryStatus)
        .filter(DeliveryStatus.id == status_id, DeliveryStatus.user_id == user_id)
        .first()
    )


def mark_acknowledged(db: Session, entry: DeliveryStatus) -> DeliveryStatus:
    """Mark that a human contact explicitly acknowledged the delivered notification."""
    entry.acknowledged = True
    entry.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(entry)
    return entry
