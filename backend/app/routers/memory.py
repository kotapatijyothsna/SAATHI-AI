"""Consent-based Personal Memory endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.memory import (
    MemoryConsentUpdate,
    MemoryCreate,
    MemoryListResponse,
    MemoryOut,
    MemoryUpdate,
)
from backend.app.services import memory_service

router = APIRouter(prefix="/api/memory", tags=["Personal Memory"])


@router.get("", response_model=MemoryListResponse)
def get_memories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = memory_service.is_memory_consent_enabled(current_user)
    rows = memory_service.list_memories(db, current_user.id)
    return MemoryListResponse(
        memory_consent=consent,
        memories=[MemoryOut.model_validate(r) for r in rows],
    )


@router.patch("/consent", response_model=MemoryConsentUpdate)
def update_memory_consent(
    payload: MemoryConsentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = memory_service.set_memory_consent(db, current_user, payload.memory_consent)
    return MemoryConsentUpdate(memory_consent=updated)


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory(
    payload: MemoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        row = memory_service.create_memory(db, current_user, payload)
        return MemoryOut.model_validate(row)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))


@router.put("/{memory_id}", response_model=MemoryOut)
def update_memory(
    memory_id: int,
    payload: MemoryUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = memory_service.get_memory(db, current_user.id, memory_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    updated = memory_service.update_memory(db, row, payload)
    return MemoryOut.model_validate(updated)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = memory_service.get_memory(db, current_user.id, memory_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory not found.")
    memory_service.delete_memory(db, row)
