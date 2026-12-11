"""Family Circle, Role-Based Permissions, Consented Summaries, Messages & Corrections service."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.models.care_circle import CareTask, FamilyMember, FamilyMessage, FamilyPermission
from backend.app.models.companion import SafetyCheckin
from backend.app.models.medication import Medication
from backend.app.models.reminder import Reminder
from backend.app.models.user import User
from backend.app.schemas.care_circle import (
    FamilyMemberInviteRequest,
    FamilyMemberUpdate,
    FamilyMessageCreate,
)
from backend.app.services import audit_service

ROLE_ACTION_IMPLICATIONS: dict[str, set[str]] = {
    "view": {"view"},
    "emergency_contact": {"view", "emergency_contact"},
    "approve": {"view", "approve"},
    "coordinate": {"view", "approve", "coordinate", "emergency_contact"},
}


def serialize_member(member: FamilyMember) -> dict[str, Any]:
    active_perms = [p for p in member.permissions if p.revoked_at is None]
    return {
        "id": member.id,
        "owner_user_id": member.owner_user_id,
        "member_user_id": member.member_user_id,
        "name": member.name,
        "email": member.email,
        "phone": member.phone,
        "relationship_label": member.relationship_label,
        "role": member.role,
        "invite_code": member.invite_code,
        "invite_status": member.invite_status,
        "escalation_order": member.escalation_order,
        "availability_preferences": member.availability_preferences,
        "created_at": member.created_at,
        "accepted_at": member.accepted_at,
        "revoked_at": member.revoked_at,
        "active_permissions": active_perms,
    }


def list_family_members(db: Session, owner_user_id: int) -> list[FamilyMember]:
    return (
        db.query(FamilyMember)
        .filter(FamilyMember.owner_user_id == owner_user_id)
        .order_by(FamilyMember.escalation_order.asc(), FamilyMember.id.asc())
        .all()
    )


def get_family_member(db: Session, owner_user_id: int, member_id: int) -> Optional[FamilyMember]:
    return (
        db.query(FamilyMember)
        .filter(FamilyMember.id == member_id, FamilyMember.owner_user_id == owner_user_id)
        .first()
    )


def invite_family_member(db: Session, owner_user: User, data: FamilyMemberInviteRequest) -> FamilyMember:
    code = f"SAATHI-{secrets.token_hex(4).upper()}"
    member = FamilyMember(
        owner_user_id=owner_user.id,
        name=data.name.strip(),
        email=str(data.email).strip().lower(),
        phone=data.phone.strip() if data.phone else None,
        relationship_label=data.relationship_label.strip() if data.relationship_label else None,
        role=data.role,
        invite_code=code,
        invite_status="pending",
        escalation_order=data.escalation_order,
        availability_preferences=data.availability_preferences.strip() if data.availability_preferences else None,
    )
    db.add(member)
    db.flush()

    for scope in dict.fromkeys(data.data_scopes):
        db.add(
            FamilyPermission(
                user_id=owner_user.id,
                family_member_id=member.id,
                data_scope=scope,
                action_scope=data.role,
            )
        )

    db.commit()
    db.refresh(member)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=owner_user.id,
        actor_name=owner_user.full_name,
        actor_role="user",
        action="invited",
        object_type="family_member",
        object_id=member.id,
        reason=f"Invited {member.name} with role '{member.role}'",
        details={"scopes": list(dict.fromkeys(data.data_scopes))},
    )
    return member


def accept_invite(db: Session, current_user: User, invite_code: str) -> FamilyMember:
    member = (
        db.query(FamilyMember)
        .filter(FamilyMember.invite_code == invite_code.strip().upper())
        .first()
    )
    if not member or member.invite_status == "revoked":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Valid invite not found or already revoked.")

    if member.owner_user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot accept your own family invite.")

    if member.email.lower() != current_user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This invite was issued for a different email address.",
        )

    member.member_user_id = current_user.id
    member.invite_status = "accepted"
    member.accepted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(member)

    audit_service.record_audit(
        db=db,
        owner_user_id=member.owner_user_id,
        actor_user_id=current_user.id,
        actor_name=current_user.full_name,
        actor_role="family",
        action="accepted",
        object_type="family_member",
        object_id=member.id,
        reason=f"{current_user.full_name} joined family circle",
    )
    return member


def update_family_member(
    db: Session,
    owner_user: User,
    member: FamilyMember,
    data: FamilyMemberUpdate,
) -> FamilyMember:
    updates = data.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(member, key, value)
    db.commit()
    db.refresh(member)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=owner_user.id,
        actor_name=owner_user.full_name,
        actor_role="user",
        action="changed",
        object_type="family_member",
        object_id=member.id,
        reason="Updated family member role or availability",
        details=updates,
    )
    return member


def revoke_family_member(db: Session, owner_user: User, member: FamilyMember) -> FamilyMember:
    now = datetime.now(timezone.utc)
    member.invite_status = "revoked"
    member.revoked_at = now
    for perm in member.permissions:
        if perm.revoked_at is None:
            perm.revoked_at = now
    db.commit()
    db.refresh(member)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=owner_user.id,
        actor_name=owner_user.full_name,
        actor_role="user",
        action="permission_revoked",
        object_type="family_member",
        object_id=member.id,
        reason=f"Revoked family circle access for {member.name}",
    )
    return member


def grant_permission(
    db: Session,
    owner_user: User,
    member: FamilyMember,
    data_scope: str,
    action_scope: str,
) -> FamilyPermission:
    if member.invite_status == "revoked":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot grant permissions to a revoked member.")

    existing = (
        db.query(FamilyPermission)
        .filter(
            FamilyPermission.family_member_id == member.id,
            FamilyPermission.data_scope == data_scope,
            FamilyPermission.revoked_at.is_(None),
        )
        .first()
    )
    if existing:
        existing.action_scope = action_scope
        db.commit()
        db.refresh(existing)
        perm = existing
    else:
        perm = FamilyPermission(
            user_id=owner_user.id,
            family_member_id=member.id,
            data_scope=data_scope,
            action_scope=action_scope,
        )
        db.add(perm)
        db.commit()
        db.refresh(perm)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=owner_user.id,
        actor_name=owner_user.full_name,
        actor_role="user",
        action="permission_granted",
        object_type="permission",
        object_id=perm.id,
        reason=f"Granted {action_scope} access to {data_scope} for {member.name}",
    )
    return perm


def revoke_permission(db: Session, owner_user: User, perm: FamilyPermission) -> FamilyPermission:
    if perm.revoked_at is None:
        perm.revoked_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(perm)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=owner_user.id,
        actor_name=owner_user.full_name,
        actor_role="user",
        action="permission_revoked",
        object_type="permission",
        object_id=perm.id,
        reason=f"Revoked {perm.data_scope} ({perm.action_scope}) permission",
    )
    return perm


def get_linked_elders(db: Session, caregiver_user: User) -> list[dict[str, Any]]:
    memberships = (
        db.query(FamilyMember)
        .filter(
            FamilyMember.member_user_id == caregiver_user.id,
            FamilyMember.invite_status == "accepted",
            FamilyMember.revoked_at.is_(None),
        )
        .all()
    )
    out: list[dict[str, Any]] = []
    for m in memberships:
        owner = db.query(User).filter(User.id == m.owner_user_id).first()
        if not owner:
            continue
        active = [p for p in m.permissions if p.revoked_at is None]
        out.append(
            {
                "family_member_id": m.id,
                "owner_user_id": owner.id,
                "owner_name": owner.full_name,
                "owner_email": owner.email,
                "role": m.role,
                "relationship_label": m.relationship_label,
                "active_scopes": sorted({p.data_scope for p in active}),
                "action_scopes": sorted({p.action_scope for p in active} | {m.role}),
            }
        )
    return out


def require_family_access(
    db: Session,
    actor_user: User,
    owner_user_id: int,
    data_scope: str,
    required_action: str = "view",
) -> tuple[User, str, Optional[FamilyMember]]:
    """Verify either owner self-access or active consented FamilyPermission for caregiver."""
    owner = db.query(User).filter(User.id == owner_user_id).first()
    if not owner:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care account not found.")

    if actor_user.id == owner_user_id:
        return owner, "user", None

    member = (
        db.query(FamilyMember)
        .filter(
            FamilyMember.owner_user_id == owner_user_id,
            FamilyMember.member_user_id == actor_user.id,
            FamilyMember.invite_status == "accepted",
            FamilyMember.revoked_at.is_(None),
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not an active member of this family circle.")

    active_perms = [
        p
        for p in member.permissions
        if p.revoked_at is None and p.data_scope == data_scope
    ]
    if not active_perms:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission for '{data_scope}' has not been granted or was revoked.",
        )

    allowed_actions = set(ROLE_ACTION_IMPLICATIONS.get(member.role, {"view"}))
    for p in active_perms:
        allowed_actions |= ROLE_ACTION_IMPLICATIONS.get(p.action_scope, {"view"})

    if required_action not in allowed_actions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{member.role}' lacks '{required_action}' permission on '{data_scope}'.",
        )
    return owner, "family", member


def build_consented_summary(
    db: Session,
    owner_user: User,
    actor_user: User,
    period: str = "daily",
) -> dict[str, Any]:
    is_owner = actor_user.id == owner_user.id
    sharing_enabled = bool(owner_user.profile and owner_user.profile.share_daily_summary)

    if not is_owner:
        member = (
            db.query(FamilyMember)
            .filter(
                FamilyMember.owner_user_id == owner_user.id,
                FamilyMember.member_user_id == actor_user.id,
                FamilyMember.invite_status == "accepted",
                FamilyMember.revoked_at.is_(None),
            )
            .first()
        )
        if not member:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not an active family circle member.")
        allowed_scopes = {p.data_scope for p in member.permissions if p.revoked_at is None}
        if not sharing_enabled or "summaries" not in allowed_scopes:
            return {
                "owner_user_id": owner_user.id,
                "owner_name": owner_user.full_name,
                "period": period,
                "sharing_enabled": False,
                "allowed_scopes": sorted(allowed_scopes),
                "notice": "Summary sharing is paused or not consented by the older adult.",
            }
    else:
        allowed_scopes = {"reminders", "medications", "checkins", "tasks", "summaries"}

    days = 7 if period == "weekly" else 1
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    result: dict[str, Any] = {
        "owner_user_id": owner_user.id,
        "owner_name": owner_user.full_name,
        "period": period,
        "sharing_enabled": True if is_owner else sharing_enabled,
        "allowed_scopes": sorted(allowed_scopes),
        "notice": "Shows only sections explicitly consented by the older adult.",
    }

    if "reminders" in allowed_scopes:
        rems = db.query(Reminder).filter(Reminder.user_id == owner_user.id, Reminder.created_at >= cutoff).all()
        result["reminders_summary"] = {
            "total": len(rems),
            "completed": sum(1 for r in rems if r.is_completed),
            "upcoming": sum(1 for r in rems if not r.is_completed),
        }

    if "medications" in allowed_scopes:
        meds = db.query(Medication).filter(Medication.user_id == owner_user.id, Medication.is_active.is_(True)).all()
        result["medications_summary"] = {
            "active_notes": len(meds),
            "names": [m.name for m in meds[:10]],
        }

    if "checkins" in allowed_scopes:
        chks = db.query(SafetyCheckin).filter(SafetyCheckin.user_id == owner_user.id, SafetyCheckin.created_at >= cutoff).all()
        result["checkins_summary"] = {
            "total": len(chks),
            "confirmed": sum(1 for c in chks if c.status == "confirmed"),
            "missed": sum(1 for c in chks if c.status == "missed"),
        }

    if "tasks" in allowed_scopes:
        tasks = db.query(CareTask).filter(CareTask.user_id == owner_user.id).all()
        result["tasks_summary"] = {
            "total": len(tasks),
            "awaiting_approval": sum(1 for t in tasks if t.status == "awaiting_approval"),
            "accepted": sum(1 for t in tasks if t.status == "accepted"),
            "completed": sum(1 for t in tasks if t.status == "completed"),
            "failed": sum(1 for t in tasks if t.status == "failed"),
        }

    return result


def list_family_messages(db: Session, owner_user_id: int, include_private: bool = True) -> list[FamilyMessage]:
    query = db.query(FamilyMessage).filter(FamilyMessage.owner_user_id == owner_user_id)
    if not include_private:
        query = query.filter(FamilyMessage.shared_with_family.is_(True))
    return query.order_by(FamilyMessage.created_at.desc(), FamilyMessage.id.desc()).limit(100).all()


def create_family_message(
    db: Session,
    owner_user_id: int,
    actor_user: User,
    actor_role: str,
    data: FamilyMessageCreate,
) -> FamilyMessage:
    msg = FamilyMessage(
        owner_user_id=owner_user_id,
        sender_user_id=actor_user.id,
        sender_name=actor_user.full_name,
        sender_role=actor_role,
        recipient_member_id=data.recipient_member_id,
        message_type=data.message_type,
        content=data.content.strip(),
        shared_with_family=data.shared_with_family,
        related_object_type=data.related_object_type,
        related_object_id=data.related_object_id,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user_id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action=data.message_type,
        object_type=data.related_object_type or "family_message",
        object_id=data.related_object_id or msg.id,
        reason=data.content.strip()[:200],
    )
    return msg
