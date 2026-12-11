"""CareTask, Appointment Checklist, Follow-up, and Transport/Service Discovery service."""

from __future__ import annotations

import json
from datetime import datetime, time, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.models.care_circle import CareTask, FamilyMember
from backend.app.models.user import User
from backend.app.schemas.care_circle import (
    AppointmentChecklistData,
    CareTaskCreate,
    CareTaskUpdate,
    ServiceOptionOut,
)
from backend.app.schemas.reminder import ReminderCreate
from backend.app.services import audit_service, reminder_service
from backend.app.services.notification_service import create_notification

VALID_TASK_STATUSES = {
    "proposed",
    "awaiting_approval",
    "accepted",
    "in_progress",
    "completed",
    "failed",
    "cancelled",
}

SERVICE_CATALOG: list[dict[str, str]] = [
    {
        "provider_id": "local-cab-assist",
        "provider_name": "Senior-Friendly Local Cab (Simulated Preview)",
        "service_type": "cab",
        "verification_scope": "Driver ID & vehicle number shown prior to confirmation (demo catalog)",
        "estimated_cost": "₹180 – ₹320 (estimate based on city base fare)",
        "eta_or_window": "15–20 mins pickup window",
        "cancellation_policy": "Free cancellation up to 15 mins before pickup; ₹50 thereafter",
        "notes": "Requires explicit older-adult or approver confirmation before booking.",
    },
    {
        "provider_id": "local-auto-stand",
        "provider_name": "Verified Neighbourhood Auto Stand (Simulated Preview)",
        "service_type": "auto",
        "verification_scope": "Pre-registered local stand contact with phone verification",
        "estimated_cost": "₹90 – ₹160 (short-trip estimate)",
        "eta_or_window": "10–15 mins pickup window",
        "cancellation_policy": "Free cancellation anytime before dispatch",
        "notes": "Cash or UPI directly to driver; never share OTPs or PINs.",
    },
    {
        "provider_id": "clinic-shuttle",
        "provider_name": "Hospital Assisted Transport Desk (Simulated Preview)",
        "service_type": "hospital_shuttle",
        "verification_scope": "Hospital helpdesk coordination (verify directly with clinic)",
        "estimated_cost": "₹0 – ₹250 (depends on hospital distance)",
        "eta_or_window": "Scheduled 45 mins prior to appointment",
        "cancellation_policy": "Free cancellation up to 2 hours prior",
        "notes": "Wheelchair assistance requestable in checklist notes.",
    },
    {
        "provider_id": "pharmacy-local",
        "provider_name": "Neighbourhood Pharmacy Refill Delivery (Simulated Preview)",
        "service_type": "pharmacy_delivery",
        "verification_scope": "Prescription check required at delivery; no automated dosage changes",
        "estimated_cost": "₹25 – ₹40 delivery fee + medicine MRP",
        "eta_or_window": "60–90 mins delivery window",
        "cancellation_policy": "Free cancellation before pharmacy dispatch",
        "notes": "User or caregiver must verify medicine strip against original prescription.",
    },
    {
        "provider_id": "verified-companion-helper",
        "provider_name": "Pre-Approved Local Escort / Home Helper (Simulated Preview)",
        "service_type": "home_helper",
        "verification_scope": "Requires prior approval by older adult in Family/Helper Circle",
        "estimated_cost": "₹300 / visit (transparent hourly/visit rate)",
        "eta_or_window": "Scheduled slot with 30-min arrival alert",
        "cancellation_policy": "Free cancellation up to 3 hours before visit",
        "notes": "Home address is shared only after explicit approval.",
    },
]


def discover_services(service_type: Optional[str] = None, destination: Optional[str] = None) -> list[ServiceOptionOut]:
    """Return transparent local transport & service options with explicit cost & cancellation terms."""
    out: list[ServiceOptionOut] = []
    for item in SERVICE_CATALOG:
        if service_type and service_type != "all" and item["service_type"] != service_type:
            continue
        notes = item["notes"]
        if destination:
            notes = f"{notes} Destination: {destination.strip()}."
        out.append(ServiceOptionOut(**{**item, "notes": notes}))
    return out


def _parse_checklist(raw: Optional[str]) -> AppointmentChecklistData:
    if not raw:
        return AppointmentChecklistData()
    try:
        return AppointmentChecklistData(**json.loads(raw))
    except Exception:
        return AppointmentChecklistData()


def serialize_task(db: Session, task: CareTask) -> dict[str, Any]:
    member_name: Optional[str] = None
    if task.assigned_member_id:
        member = db.query(FamilyMember).filter(FamilyMember.id == task.assigned_member_id).first()
        if member:
            member_name = member.name

    return {
        "id": task.id,
        "user_id": task.user_id,
        "title": task.title,
        "description": task.description,
        "task_type": task.task_type,
        "status": task.status,
        "due_at": task.due_at,
        "follow_up_date": task.follow_up_date,
        "follow_up_notes": task.follow_up_notes,
        "location_name": task.location_name,
        "location_address": task.location_address,
        "checklist": _parse_checklist(task.checklist_json),
        "transport_provider": task.transport_provider,
        "estimated_cost": task.estimated_cost,
        "cancellation_policy": task.cancellation_policy,
        "booking_status": task.booking_status,
        "requires_approval": task.requires_approval,
        "approval_state": task.approval_state,
        "assigned_member_id": task.assigned_member_id,
        "assigned_member_name": member_name,
        "assigned_status": task.assigned_status,
        "failure_reason": task.failure_reason,
        "inaccuracy_note": task.inaccuracy_note,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


def list_care_tasks(db: Session, owner_user_id: int, status_filter: Optional[str] = None) -> list[CareTask]:
    query = db.query(CareTask).filter(CareTask.user_id == owner_user_id)
    if status_filter and status_filter != "all":
        query = query.filter(CareTask.status == status_filter)
    return query.order_by(CareTask.created_at.desc(), CareTask.id.desc()).all()


def get_care_task(db: Session, owner_user_id: int, task_id: int) -> Optional[CareTask]:
    return (
        db.query(CareTask)
        .filter(CareTask.id == task_id, CareTask.user_id == owner_user_id)
        .first()
    )


def create_care_task(
    db: Session,
    owner_user: User,
    actor_user: User,
    actor_role: str,
    data: CareTaskCreate,
) -> CareTask:
    assigned_member_id: Optional[int] = None
    assigned_status = "unassigned"
    if data.assigned_member_id is not None:
        member = (
            db.query(FamilyMember)
            .filter(
                FamilyMember.id == data.assigned_member_id,
                FamilyMember.owner_user_id == owner_user.id,
                FamilyMember.invite_status != "revoked",
            )
            .first()
        )
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Family member not found.")
        assigned_member_id = member.id
        assigned_status = "offered"

    initial_status = "awaiting_approval" if (data.requires_approval or assigned_member_id) else "proposed"
    approval_state = "pending" if data.requires_approval else "not_required"
    booking_status = "proposed" if data.transport_provider else "none"

    checklist_json = (
        data.checklist.model_dump_json()
        if data.checklist is not None
        else AppointmentChecklistData().model_dump_json()
    )

    task = CareTask(
        user_id=owner_user.id,
        title=data.title.strip(),
        description=data.description.strip() if data.description else None,
        task_type=data.task_type,
        status=initial_status,
        due_at=data.due_at,
        follow_up_date=data.follow_up_date,
        follow_up_notes=data.follow_up_notes.strip() if data.follow_up_notes else None,
        location_name=data.location_name.strip() if data.location_name else None,
        location_address=data.location_address.strip() if data.location_address else None,
        checklist_json=checklist_json,
        transport_provider=data.transport_provider.strip() if data.transport_provider else None,
        estimated_cost=data.estimated_cost.strip() if data.estimated_cost else None,
        cancellation_policy=data.cancellation_policy.strip() if data.cancellation_policy else None,
        booking_status=booking_status,
        requires_approval=data.requires_approval,
        approval_state=approval_state,
        assigned_member_id=assigned_member_id,
        assigned_status=assigned_status,
        created_by_user_id=actor_user.id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    if data.create_follow_up_reminder and data.follow_up_date:
        tz_name = owner_user.profile.timezone if owner_user.profile and owner_user.profile.timezone else "Asia/Kolkata"
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("UTC")
        follow_dt = datetime.combine(data.follow_up_date, time(9, 0), tzinfo=tz).astimezone(timezone.utc)
        reminder_service.create_reminder(
            db,
            owner_user.id,
            ReminderCreate(
                title=f"Follow-up: {task.title}",
                description=data.follow_up_notes or f"Scheduled follow-up for {task.title}",
                category="appointment",
                remind_at=follow_dt,
            ),
        )

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user.id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action="requested",
        object_type="care_task",
        object_id=task.id,
        reason=f"Created {task.task_type} task '{task.title}'",
        details={"status": task.status, "requires_approval": task.requires_approval},
    )
    return task


def update_care_task(
    db: Session,
    owner_user_id: int,
    actor_user: User,
    actor_role: str,
    task: CareTask,
    data: CareTaskUpdate,
) -> CareTask:
    updates = data.model_dump(exclude_unset=True)
    if "checklist" in updates:
        checklist_obj = updates.pop("checklist")
        task.checklist_json = (
            AppointmentChecklistData(**checklist_obj).model_dump_json()
            if checklist_obj is not None
            else task.checklist_json
        )
    if updates.get("transport_provider"):
        task.booking_status = "proposed"

    for key, value in updates.items():
        setattr(task, key, value)

    db.commit()
    db.refresh(task)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user_id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action="changed",
        object_type="care_task",
        object_id=task.id,
        reason=data.inaccuracy_note or "Updated care task details",
        details={"updated_fields": sorted(list(updates.keys()))},
    )
    return task


def approve_care_task(
    db: Session,
    owner_user_id: int,
    actor_user: User,
    actor_role: str,
    task: CareTask,
    decision: str,
    reason: Optional[str] = None,
) -> CareTask:
    if decision == "approve":
        task.approval_state = "approved"
        if task.transport_provider:
            task.booking_status = "booked_simulated"
        if task.status in ("proposed", "awaiting_approval"):
            task.status = "accepted"
        audit_action = "approved"
    else:
        task.approval_state = "rejected"
        if task.transport_provider:
            task.booking_status = "cancelled"
        task.status = "cancelled"
        task.failure_reason = reason or "Approval rejected"
        audit_action = "rejected"

    db.commit()
    db.refresh(task)

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user_id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action=audit_action,
        object_type="care_task",
        object_id=task.id,
        reason=reason or f"Task {audit_action}",
        details={"status": task.status, "booking_status": task.booking_status},
    )
    return task


def assign_task_to_member(
    db: Session,
    owner_user_id: int,
    actor_user: User,
    actor_role: str,
    task: CareTask,
    family_member_id: int,
) -> CareTask:
    member = (
        db.query(FamilyMember)
        .filter(
            FamilyMember.id == family_member_id,
            FamilyMember.owner_user_id == owner_user_id,
            FamilyMember.invite_status != "revoked",
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Family member not found.")

    task.assigned_member_id = member.id
    task.assigned_status = "offered"
    if task.status == "proposed":
        task.status = "awaiting_approval"
    db.commit()
    db.refresh(task)

    create_notification(
        db=db,
        user_id=owner_user_id,
        title=f"Task Offered: {task.title}",
        message=f"Task '{task.title}' was offered to {member.name}. Waiting for explicit acceptance.",
        notification_type="system",
    )

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user_id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action="assigned",
        object_type="care_task",
        object_id=task.id,
        reason=f"Offered task to {member.name} (explicit acceptance required)",
        details={"family_member_id": member.id, "member_name": member.name},
    )
    return task


def respond_to_assignment(
    db: Session,
    owner_user_id: int,
    actor_user: User,
    actor_role: str,
    task: CareTask,
    decision: str,
    reason: Optional[str] = None,
) -> CareTask:
    if not task.assigned_member_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task is not assigned to a family member.")

    member = db.query(FamilyMember).filter(FamilyMember.id == task.assigned_member_id).first()
    if actor_user.id != owner_user_id and (not member or member.member_user_id != actor_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the offered family member or the account owner can respond to this assignment.",
        )

    if decision == "accept":
        task.assigned_status = "accepted"
        if task.status in ("proposed", "awaiting_approval"):
            task.status = "accepted"
        audit_action = "accepted"
        notif_msg = f"{member.name if member else actor_user.full_name} accepted task '{task.title}'."
    else:
        task.assigned_status = "declined"
        task.assigned_member_id = None
        if task.status in ("awaiting_approval", "accepted"):
            task.status = "proposed"
        audit_action = "declined"
        notif_msg = f"{member.name if member else actor_user.full_name} declined task '{task.title}'. Please reassign."

    db.commit()
    db.refresh(task)

    create_notification(
        db=db,
        user_id=owner_user_id,
        title=f"Task Assignment {audit_action.title()}: {task.title}",
        message=notif_msg,
        notification_type="system",
    )

    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user_id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action=audit_action,
        object_type="care_task",
        object_id=task.id,
        reason=reason or f"Assignment {audit_action}",
    )
    return task


def change_task_status(
    db: Session,
    owner_user_id: int,
    actor_user: User,
    actor_role: str,
    task: CareTask,
    new_status: str,
    reason: Optional[str] = None,
) -> CareTask:
    if new_status not in VALID_TASK_STATUSES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid status '{new_status}'.")

    if new_status in ("in_progress", "completed") and task.requires_approval and task.approval_state != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This task requires explicit approval before starting or completing.",
        )

    previous = task.status
    task.status = new_status
    if new_status == "failed":
        task.failure_reason = reason or "Task failed"
    elif new_status == "cancelled":
        task.failure_reason = reason or "Task cancelled"
        if task.transport_provider:
            task.booking_status = "cancelled"

    db.commit()
    db.refresh(task)

    audit_action = new_status if new_status in ("completed", "failed", "cancelled") else "changed"
    audit_service.record_audit(
        db=db,
        owner_user_id=owner_user_id,
        actor_user_id=actor_user.id,
        actor_name=actor_user.full_name,
        actor_role=actor_role,
        action=audit_action,
        object_type="care_task",
        object_id=task.id,
        reason=reason or f"Status changed from {previous} to {new_status}",
        details={"previous_status": previous, "new_status": new_status},
    )
    return task
