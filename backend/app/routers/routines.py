"""Routines CRUD endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.routine import RoutineCreate, RoutineOut, RoutineUpdate
from backend.app.services import routine_service

router = APIRouter(prefix="/api/routines", tags=["Routines"])


@router.get("", response_model=list[RoutineOut])
def get_routines(
    routine_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = routine_service.list_routine_tasks(db, current_user.id, routine_type=routine_type)
    return [RoutineOut.model_validate(r) for r in rows]


@router.post("", response_model=RoutineOut, status_code=status.HTTP_201_CREATED)
def create_routine(
    payload: RoutineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = routine_service.create_routine_task(db, current_user.id, payload)
    return RoutineOut.model_validate(row)


@router.put("/{task_id}", response_model=RoutineOut)
def update_routine(
    task_id: int,
    payload: RoutineUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = routine_service.get_routine_task(db, current_user.id, task_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine task not found.")
    updated = routine_service.update_routine_task(db, row, payload)
    return RoutineOut.model_validate(updated)


@router.patch("/{task_id}/complete", response_model=RoutineOut)
def complete_routine(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = routine_service.get_routine_task(db, current_user.id, task_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine task not found.")
    updated = routine_service.toggle_complete_routine(db, row)
    return RoutineOut.model_validate(updated)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_routine(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = routine_service.get_routine_task(db, current_user.id, task_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine task not found.")
    routine_service.delete_routine_task(db, row)
