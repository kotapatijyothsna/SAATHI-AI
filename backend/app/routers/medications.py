"""Medication Notes & Scheduled Reminders endpoints (non-diagnostic user-entered data only)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.medication import Medication, MedicationReminder
from backend.app.models.user import User
from backend.app.schemas.medication import (
    MedicationCreate,
    MedicationOut,
    MedicationReminderOut,
    MedicationUpdate,
)
from backend.app.services import medication_service

router = APIRouter(prefix="/api/medications", tags=["Medications"])


def _to_med_out(med: Medication, safety_notice: str | None = None) -> MedicationOut:
    return MedicationOut(
        id=med.id,
        user_id=med.user_id,
        name=med.name,
        tablets_per_dose=med.tablets_per_dose,
        dosage_instructions=med.dosage_instructions,
        scheduled_time=med.scheduled_time,
        frequency=med.frequency,
        start_date=med.start_date,
        end_date=med.end_date,
        notes=med.notes,
        is_active=med.is_active,
        safety_notice=safety_notice,
        created_at=med.created_at,
        updated_at=med.updated_at,
    )


def _to_rem_out(rem: MedicationReminder) -> MedicationReminderOut:
    med = rem.medication
    return MedicationReminderOut(
        id=rem.id,
        user_id=rem.user_id,
        medication_id=rem.medication_id,
        medication_name=med.name if med else "Medication",
        tablets_per_dose=med.tablets_per_dose if med else 1,
        dosage_instructions=med.dosage_instructions if med else "",
        scheduled_at=rem.scheduled_at,
        status=rem.status,
        completed_at=rem.completed_at,
        notified=rem.notified,
        created_at=rem.created_at,
    )


@router.get("", response_model=list[MedicationOut])
def get_medications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = medication_service.list_medications(db, current_user.id)
    return [_to_med_out(m) for m in rows]


@router.post("", response_model=MedicationOut, status_code=status.HTTP_201_CREATED)
def create_medication(
    payload: MedicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = medication_service.create_medication(db, current_user, payload)
    return _to_med_out(
        med,
        safety_notice="Stored strictly as entered. SAATHI AI does not prescribe or calculate medication doses.",
    )


@router.put("/{medication_id}", response_model=MedicationOut)
def update_medication(
    medication_id: int,
    payload: MedicationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = medication_service.get_medication(db, current_user.id, medication_id)
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found.")
    updated, notice = medication_service.update_medication(db, current_user, med, payload)
    return _to_med_out(updated, safety_notice=notice)


@router.delete("/{medication_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_medication(
    medication_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = medication_service.get_medication(db, current_user.id, medication_id)
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication not found.")
    medication_service.delete_medication(db, med)


@router.get("/reminders", response_model=list[MedicationReminderOut])
def get_medication_reminders(
    status_filter: str = Query(default="upcoming", alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = medication_service.list_medication_reminders(db, current_user.id, status_filter=status_filter)
    return [_to_rem_out(r) for r in rows]


@router.get("/history", response_model=list[MedicationReminderOut])
def get_medication_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = medication_service.list_medication_reminders(db, current_user.id, status_filter="all", limit=100)
    return [_to_rem_out(r) for r in rows]


@router.patch("/reminders/{reminder_id}/complete", response_model=MedicationReminderOut)
def complete_medication_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = medication_service.complete_medication_reminder(db, current_user, reminder_id)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medication reminder not found.")
    return _to_rem_out(updated)
