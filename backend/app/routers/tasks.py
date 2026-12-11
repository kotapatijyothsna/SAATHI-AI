"""Care Tasks, Appointment Preparation Checklists, Follow-up, and Transport/Service Discovery endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.user import User
from backend.app.schemas.care_circle import (
    CareTaskApprovalRequest,
    CareTaskAssignRequest,
    CareTaskCreate,
    CareTaskMemberDecision,
    CareTaskOut,
    CareTaskStatusChange,
    CareTaskUpdate,
    ServiceOptionOut,
)
from backend.app.services import care_service, family_service

router = APIRouter(tags=["Care Tasks & Everyday Assistance"])


@router.get("/api/assistance/services", response_model=list[ServiceOptionOut])
def list_service_options(
    service_type: str = Query(default="all"),
    destination: Optional[str] = Query(default=None, max_length=200),
    current_user: User = Depends(get_current_user),
):
    """Transparent transport & local service discovery with cost & cancellation terms."""
    return care_service.discover_services(service_type=service_type, destination=destination)


@router.get("/api/tasks", response_model=list[CareTaskOut])
def list_tasks(
    status_filter: str = Query(default="all", alias="status"),
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, _, _ = family_service.require_family_access(db, current_user, target_owner_id, "tasks", "view")
    rows = care_service.list_care_tasks(db, owner.id, status_filter=status_filter)
    return [CareTaskOut(**care_service.serialize_task(db, r)) for r in rows]


@router.post("/api/tasks", response_model=CareTaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: CareTaskCreate,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, target_owner_id, "tasks", "coordinate"
    )
    created = care_service.create_care_task(db, owner, current_user, actor_role, payload)
    return CareTaskOut(**care_service.serialize_task(db, created))


@router.put("/api/tasks/{task_id}", response_model=CareTaskOut)
def update_task(
    task_id: int,
    payload: CareTaskUpdate,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, target_owner_id, "tasks", "coordinate"
    )
    task = care_service.get_care_task(db, owner.id, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")
    updated = care_service.update_care_task(db, owner.id, current_user, actor_role, task, payload)
    return CareTaskOut(**care_service.serialize_task(db, updated))


@router.post("/api/tasks/{task_id}/approve", response_model=CareTaskOut)
def approve_or_reject_task(
    task_id: int,
    payload: CareTaskApprovalRequest,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, target_owner_id, "tasks", "approve"
    )
    task = care_service.get_care_task(db, owner.id, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")
    updated = care_service.approve_care_task(
        db, owner.id, current_user, actor_role, task, payload.decision, payload.reason
    )
    return CareTaskOut(**care_service.serialize_task(db, updated))


@router.post("/api/tasks/{task_id}/assign", response_model=CareTaskOut)
def offer_task_to_member(
    task_id: int,
    payload: CareTaskAssignRequest,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, target_owner_id, "tasks", "coordinate"
    )
    task = care_service.get_care_task(db, owner.id, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")
    updated = care_service.assign_task_to_member(
        db, owner.id, current_user, actor_role, task, payload.family_member_id
    )
    return CareTaskOut(**care_service.serialize_task(db, updated))


@router.post("/api/tasks/{task_id}/respond", response_model=CareTaskOut)
def respond_to_task_offer(
    task_id: int,
    payload: CareTaskMemberDecision,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, target_owner_id, "tasks", "view"
    )
    task = care_service.get_care_task(db, owner.id, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")
    updated = care_service.respond_to_assignment(
        db, owner.id, current_user, actor_role, task, payload.decision, payload.reason
    )
    return CareTaskOut(**care_service.serialize_task(db, updated))


@router.patch("/api/tasks/{task_id}/status", response_model=CareTaskOut)
def update_task_status(
    task_id: int,
    payload: CareTaskStatusChange,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, target_owner_id, "tasks", "coordinate"
    )
    task = care_service.get_care_task(db, owner.id, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care task not found.")
    updated = care_service.change_task_status(
        db, owner.id, current_user, actor_role, task, payload.status, payload.reason
    )
    return CareTaskOut(**care_service.serialize_task(db, updated))
