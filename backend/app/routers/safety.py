"""Safety check-ins and trusted contacts endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User, UserProfile
from backend.app.schemas.safety import (
    AcknowledgeRequest,
    DeliveryStatusOut,
    EmergencyCardOut,
    EmergencyEventOut,
    EmergencyTriggerRequest,
    FalseAlarmReportRequest,
    LocationUpdateRequest,
    NearbyFacilitiesResponse,
    SafetyCheckinCreate,
    SafetyCheckinOut,
    SafetySettingsOut,
    SafetySettingsUpdate,
    TrustedContactCreate,
    TrustedContactOut,
    TrustedContactUpdate,
)
from backend.app.services import DeliveryStatusService, EmergencyService, NearbyPlacesService, safety_service

router = APIRouter(prefix="/api/safety", tags=["Safety & Trusted Contacts"])


@router.get("/checkins", response_model=list[SafetyCheckinOut])
def get_checkins(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = safety_service.list_checkins(db, current_user.id)
    return [SafetyCheckinOut.model_validate(r) for r in rows]


@router.post("/checkins", response_model=SafetyCheckinOut, status_code=status.HTTP_201_CREATED)
def create_checkin(
    payload: SafetyCheckinCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.create_checkin(db, current_user.id, payload)
    return SafetyCheckinOut.model_validate(row)


@router.post("/checkins/{checkin_id}/confirm", response_model=SafetyCheckinOut)
def confirm_checkin(
    checkin_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.get_checkin(db, current_user.id, checkin_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety check-in not found.")
    confirmed = safety_service.confirm_checkin(db, row)
    return SafetyCheckinOut.model_validate(confirmed)


@router.post("/checkins/{checkin_id}/test-notify", response_model=SafetyCheckinOut)
def trigger_test_mode_notification(
    checkin_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.get_checkin(db, current_user.id, checkin_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety check-in not found.")
    if not row.is_test_mode:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Simulated notifications can only be triggered on test-mode check-ins.",
        )
    updated = safety_service.trigger_test_notification(db, current_user.id, row)
    return SafetyCheckinOut.model_validate(updated)


@router.get("/contacts", response_model=list[TrustedContactOut])
def get_trusted_contacts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = safety_service.list_trusted_contacts(db, current_user.id)
    return [TrustedContactOut.model_validate(r) for r in rows]


@router.post("/contacts", response_model=TrustedContactOut, status_code=status.HTTP_201_CREATED)
def create_trusted_contact(
    payload: TrustedContactCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.create_trusted_contact(db, current_user.id, payload)
    return TrustedContactOut.model_validate(row)


@router.put("/contacts/{contact_id}", response_model=TrustedContactOut)
def update_trusted_contact(
    contact_id: int,
    payload: TrustedContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.get_trusted_contact(db, current_user.id, contact_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trusted contact not found.")
    updated = safety_service.update_trusted_contact(db, row, payload)
    return TrustedContactOut.model_validate(updated)


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trusted_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.get_trusted_contact(db, current_user.id, contact_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trusted contact not found.")
    safety_service.delete_trusted_contact(db, row)


@router.post("/contacts/{contact_id}/verify", response_model=TrustedContactOut)
def verify_trusted_contact(
    contact_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = safety_service.get_trusted_contact(db, current_user.id, contact_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trusted contact not found.")
    updated = safety_service.verify_trusted_contact_details(db, row)
    return TrustedContactOut.model_validate(updated)


@router.get("/settings", response_model=SafetySettingsOut)
def get_safety_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return SafetySettingsOut(
        emergency_escalation_enabled=profile.emergency_escalation_enabled,
        escalation_delay_minutes=profile.escalation_delay_minutes,
        sos_test_mode_default=profile.sos_test_mode_default,
        safety_paused=profile.safety_paused,
        safety_paused_until=profile.safety_paused_until,
        safety_pause_reason=profile.safety_pause_reason,
        monitoring_enabled=profile.monitoring_enabled,
        location_sharing_enabled=profile.location_sharing_enabled,
    )


@router.put("/settings", response_model=SafetySettingsOut)
def update_safety_settings(
    payload: SafetySettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = current_user.profile
    if profile is None:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    for field_name in (
        "emergency_escalation_enabled",
        "escalation_delay_minutes",
        "sos_test_mode_default",
        "safety_paused",
        "safety_paused_until",
        "safety_pause_reason",
        "monitoring_enabled",
        "location_sharing_enabled",
    ):
        val = getattr(payload, field_name)
        if val is not None:
            setattr(profile, field_name, val)

    db.commit()
    db.refresh(profile)
    return SafetySettingsOut(
        emergency_escalation_enabled=profile.emergency_escalation_enabled,
        escalation_delay_minutes=profile.escalation_delay_minutes,
        sos_test_mode_default=profile.sos_test_mode_default,
        safety_paused=profile.safety_paused,
        safety_paused_until=profile.safety_paused_until,
        safety_pause_reason=profile.safety_pause_reason,
        monitoring_enabled=profile.monitoring_enabled,
        location_sharing_enabled=profile.location_sharing_enabled,
    )


@router.get("/emergency-card", response_model=EmergencyCardOut)
def get_emergency_card(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return EmergencyService.get_emergency_card(db, current_user)


@router.get("/sos", response_model=list[EmergencyEventOut])
def get_sos_events(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = EmergencyService.list_events(db, current_user.id)
    return [EmergencyEventOut.model_validate(r) for r in rows]


@router.post("/sos", response_model=EmergencyEventOut, status_code=status.HTTP_201_CREATED)
def trigger_sos_alert(
    payload: EmergencyTriggerRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event = EmergencyService.trigger_sos(
        db=db,
        user=current_user,
        is_test_mode=payload.is_test_mode,
        notes=payload.notes,
        latitude=payload.latitude,
        longitude=payload.longitude,
        location_accuracy_meters=payload.location_accuracy_meters,
        selected_contact_ids=payload.selected_contact_ids,
    )
    return EmergencyEventOut.model_validate(event)


@router.post("/sos/{event_id}/location", response_model=EmergencyEventOut)
def submit_sos_location(
    event_id: int,
    payload: LocationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event = EmergencyService.get_event(db, current_user.id, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety alert not found.")
    updated = EmergencyService.update_event_location(
        db=db,
        event=event,
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.location_accuracy_meters,
    )
    return EmergencyEventOut.model_validate(updated)


@router.get("/nearby-facilities", response_model=NearbyFacilitiesResponse)
async def get_nearby_emergency_facilities(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_meters: int = Query(default=5000, ge=500, le=25000),
    category: str = Query(default="all"),
    current_user: User = Depends(get_current_user),
):
    data = await NearbyPlacesService.find_nearby_emergency_facilities(
        latitude=lat,
        longitude=lon,
        radius_meters=radius_meters,
        category=category,
    )
    return NearbyFacilitiesResponse(**data)


@router.post("/sos/{event_id}/cancel", response_model=EmergencyEventOut)
def cancel_sos_alert(
    event_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event = EmergencyService.get_event(db, current_user.id, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety alert not found.")
    updated = EmergencyService.cancel_sos(db, current_user, event)
    return EmergencyEventOut.model_validate(updated)


@router.post("/sos/{event_id}/acknowledge", response_model=EmergencyEventOut)
def acknowledge_sos_alert(
    event_id: int,
    payload: AcknowledgeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event = EmergencyService.get_event(db, current_user.id, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety alert not found.")
    updated = EmergencyService.acknowledge_event(db, event, payload.acknowledged_by_name)
    return EmergencyEventOut.model_validate(updated)


@router.post("/sos/{event_id}/false-alarm", response_model=EmergencyEventOut)
def report_false_alarm(
    event_id: int,
    payload: FalseAlarmReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event = EmergencyService.get_event(db, current_user.id, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety alert not found.")
    updated = EmergencyService.report_false_alarm(
        db=db,
        owner_user=current_user,
        actor_user=current_user,
        actor_role="user",
        event=event,
        reason=payload.reason,
        reported_by_name=payload.reported_by_name,
    )
    return EmergencyEventOut.model_validate(updated)


@router.get("/delivery-status", response_model=list[DeliveryStatusOut])
def get_delivery_statuses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = DeliveryStatusService.list_delivery_statuses(db, current_user.id)
    return [DeliveryStatusOut.model_validate(r) for r in rows]


@router.post("/delivery-status/{status_id}/acknowledge", response_model=DeliveryStatusOut)
def acknowledge_delivery(
    status_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    entry = DeliveryStatusService.get_delivery_status(db, current_user.id, status_id)
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery status entry not found.")
    updated = DeliveryStatusService.mark_acknowledged(db, entry)
    return DeliveryStatusOut.model_validate(updated)
