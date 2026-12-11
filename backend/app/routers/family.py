"""Family Circle, Granular Permissions, Consented Summaries, Family Messaging & Audit Log endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.care_circle import FamilyPermission
from backend.app.models.user import User
from backend.app.schemas.care_circle import (
    AuditLogOut,
    CaregiverLinkOut,
    CorrectionReportRequest,
    FamilyMemberAcceptRequest,
    FamilyMemberInviteRequest,
    FamilyMemberOut,
    FamilyMemberUpdate,
    FamilyMessageCreate,
    FamilyMessageOut,
    FamilyPermissionOut,
    FamilySummaryOut,
    PermissionGrantRequest,
)
from backend.app.schemas.safety import EmergencyEventOut, FalseAlarmReportRequest
from backend.app.services import EmergencyService, audit_service, family_service

router = APIRouter(tags=["Family Circle, Permissions & Audit"])


@router.get("/api/family/members", response_model=list[FamilyMemberOut])
def list_circle_members(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = family_service.list_family_members(db, current_user.id)
    return [FamilyMemberOut(**family_service.serialize_member(m)) for m in rows]


@router.post("/api/family/invites", response_model=FamilyMemberOut, status_code=status.HTTP_201_CREATED)
def invite_family_member(
    payload: FamilyMemberInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = family_service.invite_family_member(db, current_user, payload)
    return FamilyMemberOut(**family_service.serialize_member(member))


@router.post("/api/family/invites/accept", response_model=FamilyMemberOut)
def accept_family_invite(
    payload: FamilyMemberAcceptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = family_service.accept_invite(db, current_user, payload.invite_code)
    return FamilyMemberOut(**family_service.serialize_member(member))


@router.put("/api/family/members/{member_id}", response_model=FamilyMemberOut)
def update_family_member(
    member_id: int,
    payload: FamilyMemberUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = family_service.get_family_member(db, current_user.id, member_id)
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Family member not found.")
    updated = family_service.update_family_member(db, current_user, member, payload)
    return FamilyMemberOut(**family_service.serialize_member(updated))


@router.post("/api/family/members/{member_id}/revoke", response_model=FamilyMemberOut)
def revoke_family_member(
    member_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = family_service.get_family_member(db, current_user.id, member_id)
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Family member not found.")
    revoked = family_service.revoke_family_member(db, current_user, member)
    return FamilyMemberOut(**family_service.serialize_member(revoked))


@router.post("/api/family/members/{member_id}/permissions", response_model=FamilyPermissionOut, status_code=status.HTTP_201_CREATED)
def grant_member_permission(
    member_id: int,
    payload: PermissionGrantRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    member = family_service.get_family_member(db, current_user.id, member_id)
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Family member not found.")
    perm = family_service.grant_permission(db, current_user, member, payload.data_scope, payload.action_scope)
    return FamilyPermissionOut.model_validate(perm)


@router.post("/api/family/permissions/{permission_id}/revoke", response_model=FamilyPermissionOut)
def revoke_member_permission(
    permission_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    perm = (
        db.query(FamilyPermission)
        .filter(FamilyPermission.id == permission_id, FamilyPermission.user_id == current_user.id)
        .first()
    )
    if not perm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission not found.")
    revoked = family_service.revoke_permission(db, current_user, perm)
    return FamilyPermissionOut.model_validate(revoked)


@router.get("/api/family/linked-elders", response_model=list[CaregiverLinkOut])
def list_linked_elders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [CaregiverLinkOut(**item) for item in family_service.get_linked_elders(db, current_user)]


@router.get("/api/family/summary", response_model=FamilySummaryOut)
def get_consented_summary(
    period: str = Query(default="daily", pattern="^(daily|weekly)$"),
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    owner = db.query(User).filter(User.id == target_owner_id).first()
    if not owner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")
    data = family_service.build_consented_summary(db, owner, current_user, period=period)
    return FamilySummaryOut(**data)


@router.get("/api/family/messages", response_model=list[FamilyMessageOut])
def get_family_messages(
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    if target_owner_id != current_user.id:
        family_service.require_family_access(db, current_user, target_owner_id, "summaries", "view")
        rows = family_service.list_family_messages(db, target_owner_id, include_private=False)
    else:
        rows = family_service.list_family_messages(db, target_owner_id, include_private=True)
    return [FamilyMessageOut.model_validate(r) for r in rows]


@router.post("/api/family/messages", response_model=FamilyMessageOut, status_code=status.HTTP_201_CREATED)
def post_family_message(
    payload: FamilyMessageCreate,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    if target_owner_id != current_user.id:
        _, actor_role, _ = family_service.require_family_access(
            db, current_user, target_owner_id, "summaries", "view"
        )
    else:
        actor_role = "user"
    msg = family_service.create_family_message(db, target_owner_id, current_user, actor_role, payload)
    return FamilyMessageOut.model_validate(msg)


@router.post("/api/family/corrections", response_model=FamilyMessageOut, status_code=status.HTTP_201_CREATED)
def submit_correction_report(
    payload: CorrectionReportRequest,
    owner_user_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    if target_owner_id != current_user.id:
        _, actor_role, _ = family_service.require_family_access(
            db, current_user, target_owner_id, "tasks", "view"
        )
    else:
        actor_role = "user"

    msg = family_service.create_family_message(
        db,
        target_owner_id,
        current_user,
        actor_role,
        FamilyMessageCreate(
            content=payload.correction_note,
            message_type="correction",
            shared_with_family=True,
            related_object_type=payload.object_type,
            related_object_id=payload.object_id,
        ),
    )
    return FamilyMessageOut.model_validate(msg)


@router.post("/api/family/sos/{event_id}/false-alarm", response_model=EmergencyEventOut)
def caregiver_report_false_alarm(
    event_id: int,
    payload: FalseAlarmReportRequest,
    owner_user_id: int = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    owner, actor_role, _ = family_service.require_family_access(
        db, current_user, owner_user_id, "checkins", "emergency_contact"
    )
    event = EmergencyService.get_event(db, owner.id, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Safety alert not found.")
    updated = EmergencyService.report_false_alarm(
        db=db,
        owner_user=owner,
        actor_user=current_user,
        actor_role=actor_role,
        event=event,
        reason=payload.reason,
        reported_by_name=payload.reported_by_name or current_user.full_name,
    )
    return EmergencyEventOut.model_validate(updated)


@router.get("/api/audit-logs", response_model=list[AuditLogOut])
def get_audit_logs(
    object_type: Optional[str] = Query(default=None),
    owner_user_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_owner_id = owner_user_id or current_user.id
    if target_owner_id != current_user.id:
        family_service.require_family_access(db, current_user, target_owner_id, "tasks", "view")
    rows = audit_service.list_audit_logs(db, target_owner_id, object_type=object_type, limit=limit)
    return [AuditLogOut(**r) for r in rows]
