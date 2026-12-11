"""Social connection reminders endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.social import SocialReminderCreate, SocialReminderOut, SocialReminderUpdate
from backend.app.services import social_service

router = APIRouter(prefix="/api/social", tags=["Social Connections"])


@router.get("/reminders", response_model=list[SocialReminderOut])
def get_social_reminders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = social_service.list_social_reminders(db, current_user.id)
    return [SocialReminderOut.model_validate(r) for r in rows]


@router.post("/reminders", response_model=SocialReminderOut, status_code=status.HTTP_201_CREATED)
def create_social_reminder(
    payload: SocialReminderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = social_service.create_social_reminder(db, current_user.id, payload)
    return SocialReminderOut.model_validate(row)


@router.put("/reminders/{reminder_id}", response_model=SocialReminderOut)
def update_social_reminder(
    reminder_id: int,
    payload: SocialReminderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = social_service.get_social_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social reminder not found.")
    updated = social_service.update_social_reminder(db, row, payload)
    return SocialReminderOut.model_validate(updated)


@router.patch("/reminders/{reminder_id}/complete", response_model=SocialReminderOut)
def toggle_social_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = social_service.get_social_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social reminder not found.")
    updated = social_service.update_social_reminder(
        db, row, SocialReminderUpdate(is_completed=not row.is_completed)
    )
    return SocialReminderOut.model_validate(updated)


@router.delete("/reminders/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_social_reminder(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = social_service.get_social_reminder(db, current_user.id, reminder_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social reminder not found.")
    social_service.delete_social_reminder(db, row)
