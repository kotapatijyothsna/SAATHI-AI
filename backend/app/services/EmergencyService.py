"""EmergencyService: GPS-aware SOS workflow with duplicate guard, cancellation, and acknowledgement."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.models.companion import EmergencyEvent
from backend.app.models.user import User
from backend.app.services import DeliveryStatusService, EmergencyEscalationService, audit_service
from backend.app.services.notification_service import create_notification


def list_events(db: Session, user_id: int, limit: int = 20) -> list[EmergencyEvent]:
    return (
        db.query(EmergencyEvent)
        .filter(EmergencyEvent.user_id == user_id)
        .order_by(EmergencyEvent.triggered_at.desc(), EmergencyEvent.id.desc())
        .limit(limit)
        .all()
    )


def get_event(db: Session, user_id: int, event_id: int) -> Optional[EmergencyEvent]:
    return (
        db.query(EmergencyEvent)
        .filter(EmergencyEvent.id == event_id, EmergencyEvent.user_id == user_id)
        .first()
    )


def build_maps_url(latitude: Optional[float], longitude: Optional[float]) -> Optional[str]:
    if latitude is None or longitude is None:
        return None
    return f"https://maps.google.com/?q={latitude:.6f},{longitude:.6f}"


def trigger_sos(
    db: Session,
    user: User,
    is_test_mode: Optional[bool] = None,
    notes: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    location_accuracy_meters: Optional[float] = None,
    selected_contact_ids: Optional[list[int]] = None,
) -> EmergencyEvent:
    """Trigger a consent-based SOS alert with GPS link and duplicate-click protection."""
    effective_test_mode = (
        bool(user.profile.sos_test_mode_default) if (is_test_mode is None and user.profile) else bool(is_test_mode)
    )

    # Duplicate SOS prevention: block accidental double-submit of uncancelled identical SOS within 15s
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=15)
    recent_active = (
        db.query(EmergencyEvent)
        .filter(
            EmergencyEvent.user_id == user.id,
            EmergencyEvent.trigger_source == "sos_button",
            EmergencyEvent.status.in_(["active", "test"]),
            EmergencyEvent.is_test_mode.is_(effective_test_mode),
            EmergencyEvent.triggered_at >= cutoff,
        )
        .order_by(EmergencyEvent.id.desc())
        .first()
    )
    if recent_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"An SOS alert (#{recent_active.id}) was just sent seconds ago. "
                "View delivery status below or cancel it before triggering another."
            ),
        )

    location_allowed = user.profile.location_sharing_enabled if user.profile else True
    eff_lat = latitude if location_allowed else None
    eff_lon = longitude if location_allowed else None
    eff_acc = location_accuracy_meters if location_allowed else None
    maps_url = build_maps_url(eff_lat, eff_lon)

    event = EmergencyEvent(
        user_id=user.id,
        trigger_source="sos_button",
        status="test" if effective_test_mode else "active",
        is_test_mode=effective_test_mode,
        notes=notes.strip() if notes else None,
        latitude=eff_lat,
        longitude=eff_lon,
        location_accuracy_meters=eff_acc,
        maps_url=maps_url,
        selected_contact_ids_json=json.dumps(selected_contact_ids) if selected_contact_ids else None,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    title = (
        f"SOS Test Alert — {user.full_name}"
        if effective_test_mode
        else f"SAATHI AI SOS Alert — {user.full_name}"
    )
    loc_line = (
        f"Location: {maps_url}. "
        if maps_url
        else ("Location sharing disabled by user consent. " if not location_allowed else "Location unavailable. ")
    )
    msg = (
        f"{user.full_name} has requested assistance. {loc_line}"
        + (f"Note: {event.notes}. " if event.notes else "")
        + (
            "(Simulated test mode — no external emergency services contacted.)"
            if effective_test_mode
            else "Selected consented trusted contacts notified. SAATHI AI does not call emergency services automatically."
        )
    )

    EmergencyEscalationService.dispatch_to_consented_contacts(
        db=db,
        user_id=user.id,
        title=title,
        message=msg,
        is_test_mode=effective_test_mode,
        emergency_event=event,
        selected_contact_ids=selected_contact_ids,
        latitude=eff_lat,
        longitude=eff_lon,
        maps_url=maps_url,
    )
    audit_service.record_audit(
        db=db,
        owner_user_id=user.id,
        actor_user_id=user.id,
        actor_name=user.full_name,
        actor_role="user",
        action="requested",
        object_type="sos_event",
        object_id=event.id,
        reason="Triggered SOS button" + (" (test mode)" if effective_test_mode else ""),
    )
    db.refresh(event)
    return event


def update_event_location(
    db: Session,
    event: EmergencyEvent,
    latitude: float,
    longitude: float,
    accuracy_meters: Optional[float] = None,
) -> EmergencyEvent:
    event.latitude = latitude
    event.longitude = longitude
    event.location_accuracy_meters = accuracy_meters
    event.maps_url = build_maps_url(latitude, longitude)
    db.commit()
    db.refresh(event)
    return event


def cancel_sos(db: Session, user: User, event: EmergencyEvent) -> EmergencyEvent:
    event.status = "cancelled"
    event.cancelled_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(event)

    create_notification(
        db=db,
        user_id=user.id,
        title="Safety Alert Cancelled",
        message=(
            f"The safety help alert (#{event.id}) was cancelled by {user.full_name}. "
            "No further notifications will be sent for this alert."
        ),
        notification_type="safety",
        is_test=event.is_test_mode,
    )
    audit_service.record_audit(
        db=db,
        owner_user_id=user.id,
        actor_user_id=user.id,
        actor_name=user.full_name,
        actor_role="user",
        action="cancelled",
        object_type="sos_event",
        object_id=event.id,
        reason="Cancelled SOS alert (I am okay)",
    )
    return event


def report_false_alarm(
    db: Session,
    owner_user: User,
    actor_user: User,
    actor_role: str,
    event: EmergencyEvent,
    reason: str,
    reported_by_name: Optional[str] = None,
) -> EmergencyEvent:
    reporter = (reported_by_name or actor_user.full_name).strip()
    event.is_false_alarm = True
    event.false_alarm_reason = reason.strip()
    event.reported_by_name = reporter
    event.status = "cancelled"
    if not event.cancelled_at:
        event.cancelled_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(event)

    create_notification(
        db=db,
        user_id=owner_user.id,
        title="False Alarm Reported",
        message=f"Alert #{event.id} marked as false alarm by {reporter}: {event.false_alarm_reason}",
        notification_type="safety",
        is_test=event.is_test_mode,
    )
    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=actor_user.id,
        actor_name=reporter,
        actor_role=actor_role,
        action="false_alarm_reported",
        object_type="sos_event",
        object_id=event.id,
        reason=event.false_alarm_reason,
    )
    return event


def get_emergency_card(db: Session, user: User) -> dict:
    from backend.app.services.safety_service import list_trusted_contacts

    profile = user.profile
    contacts = [c for c in list_trusted_contacts(db, user.id) if c.notify_consent]
    share_addr = bool(profile.share_address_in_emergency) if profile else True
    share_med = bool(profile.share_medical_notes_in_emergency) if profile else False
    return {
        "full_name": user.full_name,
        "phone_number": profile.phone_number if profile else None,
        "preferred_language": profile.preferred_language if profile else "en",
        "home_address": profile.home_address if (profile and share_addr) else None,
        "preferred_hospital": profile.preferred_hospital if profile else None,
        "emergency_medical_notes": profile.emergency_medical_notes if (profile and share_med) else None,
        "share_address_in_emergency": share_addr,
        "share_medical_notes_in_emergency": share_med,
        "national_emergency_number": "112",
        "ambulance_number": "108",
        "consented_contacts": contacts,
        "disclaimer": (
            "In India, call 112 (National Emergency) or 108 (Ambulance) directly in a life-threatening emergency. "
            "Fields hidden unless explicitly approved by the user."
        ),
    }


def acknowledge_event(
    db: Session,
    event: EmergencyEvent,
    acknowledged_by_name: Optional[str] = None,
) -> EmergencyEvent:
    event.status = "acknowledged"
    event.acknowledged_at = datetime.now(timezone.utc)
    event.acknowledged_by_name = (acknowledged_by_name or "Trusted Contact").strip()
    db.commit()

    for delivery in event.deliveries:
        if not delivery.acknowledged:
            DeliveryStatusService.mark_acknowledged(db, delivery)

    audit_service.record_audit(
        db=db,
        owner_user_id=event.user_id,
        actor_user_id=None,
        actor_name=event.acknowledged_by_name,
        actor_role="family",
        action="acknowledged",
        object_type="sos_event",
        object_id=event.id,
        reason="Human contact acknowledged SOS alert",
    )
    db.refresh(event)
    return event
