"""Safety check-ins and trusted contacts endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.safety import (
    SafetyCheckinCreate,
    SafetyCheckinOut,
    TrustedContactCreate,
    TrustedContactOut,
    TrustedContactUpdate,
)
from backend.app.services import safety_service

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
