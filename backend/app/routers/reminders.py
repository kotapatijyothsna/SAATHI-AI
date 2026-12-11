"""Smart Reminders CRUD endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.reminder import ReminderCreate, ReminderOut, ReminderUpdate
from backend.app.services import reminder_service

router = APIRouter(prefix="/api/reminders", tags=["Reminders"])


@router.get("", response_model=list[ReminderOut])
def get_reminders(
    status_filter: Optional[str] = None,
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = reminder_service.list_reminders(
        db, current_user.id, status_filter=status_filter, category=category
    )
    return [ReminderOut.model_validate(r) for r in rows]


@router.post("", response_model=ReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder(
    payload: ReminderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_recurring and not payload.recurrence_pattern:
        raise HTTPException(
            status_code=422,
            detail="recurrence_pattern is required when is_recurring is true.",
        )
    row = reminder_service.create_reminder(db, current_user.id, payload)
    return ReminderOut.model_validate(row)


@router.put("/{reminder_id}", response_model=ReminderOut)
def update_reminder(
    reminder_id: int,
    payload: ReminderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = reminder_service.get_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    updated = reminder_service.update_reminder(db, row, payload)
    return ReminderOut.model_validate(updated)


@router.patch("/{reminder_id}/complete", response_model=ReminderOut)
def complete_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = reminder_service.get_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    updated = reminder_service.toggle_complete_reminder(db, row)
    return ReminderOut.model_validate(updated)


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = reminder_service.get_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    reminder_service.delete_reminder(db, row)
