"""Care Journey Orchestrator.

Blueprint Section 4 differentiators implemented here:
  1. Care Journey Orchestrator  - one request -> dependent steps with owners, deadlines, approvals.
  2. Family Responsibility Allocator - suggest an eligible opted-in member, explicit accept/decline,
     auto-offer to the next person on decline/timeout, escalate to the older adult only if nobody accepts.
  3. Daily Plan Recovery Engine - an appointment change produces a *proposal* listing every dependent
     step it affects; nothing changes until the older adult (or an approver) applies it.
 10. Completion Verification - each step climbs an explicit ladder
     (proposed -> awaiting_approval -> approved -> submitted -> provider_confirmed -> completed).
     A step can only be completed by a human, after its dependencies, approval and provider
     confirmation are in place. Simulated providers are always labelled as simulations.

The policy gate (`_policy_check`) is deterministic code. The LLM never decides whether an action is allowed.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.models.care_circle import CareTask, FamilyMember
from backend.app.models.journey import CareJourney, JourneyChangeProposal, JourneyStep
from backend.app.models.reminder import Reminder
from backend.app.models.user import User
from backend.app.schemas.journey import JourneyCreate
from backend.app.schemas.reminder import ReminderCreate, ReminderUpdate
from backend.app.services import audit_service, care_service, reminder_service
from backend.app.services.notification_service import create_notification

DONE_STATES = {"completed", "skipped"}
TERMINAL_STATES = {"completed", "skipped", "failed", "cancelled"}
LADDER = ["proposed", "awaiting_approval", "approved", "submitted", "provider_confirmed", "completed"]
OFFER_WINDOW = timedelta(hours=2)
TRANSPORT_LEAD = timedelta(minutes=45)
REMINDER_LEAD = timedelta(hours=2)

STEP_PREFERENCE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "companion": ("appointment", "hospital", "visit", "companion", "accompany", "doctor"),
    "transport": ("transport", "drive", "driving", "ride", "car", "pickup"),
    "documents": ("documents", "paperwork", "admin"),
    "refill_pickup": ("pharmacy", "medicine", "errand", "shopping", "refill"),
}


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _tz_for(user: User) -> ZoneInfo:
    name = user.profile.timezone if user.profile and user.profile.timezone else "Asia/Kolkata"
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("Asia/Kolkata")


def _fmt_local(dt: Optional[datetime], tz: ZoneInfo) -> str:
    dt = _utc(dt)
    return dt.astimezone(tz).strftime("%a %d %b, %I:%M %p") if dt else "—"


def _deps(step: JourneyStep) -> list[str]:
    return [k for k in (step.depends_on or "").split(",") if k]


def _audit(db: Session, journey: CareJourney, actor: User, actor_role: str, action: str, reason: str, **details):
    audit_service.record_audit(
        db=db,
        owner_user_id=journey.user_id,
        actor_user_id=actor.id if actor else None,
        actor_name=actor.full_name if actor else "SAATHI System",
        actor_role=actor_role if actor else "system",
        action=action,
        object_type="care_journey",
        object_id=journey.id,
        reason=reason,
        details=details or None,
    )


def _notify_owner_and_member(db: Session, journey: CareJourney, title: str, message: str, member: Optional[FamilyMember] = None):
    create_notification(db, journey.user_id, title, message, notification_type="system")
    if member and member.member_user_id and member.member_user_id != journey.user_id:
        create_notification(db, member.member_user_id, title, message, notification_type="system")


# ======================================================================= plan builder


def _build_appointment_steps(journey: CareJourney, tz: ZoneInfo) -> list[dict[str, Any]]:
    appt = _utc(journey.appointment_at)
    where = journey.location_name or "the clinic"
    what = journey.purpose or "Appointment"
    steps: list[dict[str, Any]] = [
        {
            "step_key": "confirm_appointment",
            "step_type": "confirmation",
            "title": f"Confirm {what.lower()} with {where}",
            "detail": f"Call {where} to confirm the slot on {_fmt_local(appt, tz)}. Mark done once the clinic confirms.",
            "due_at": appt - timedelta(hours=18) if appt else None,
        },
        {
            "step_key": "prepare_documents",
            "step_type": "documents",
            "title": "Prepare documents & questions",
            "detail": "ID card, old reports, your medicine list, insurance card, "
            "and the questions you want to ask.",
            "due_at": appt - timedelta(hours=12) if appt else None,
        },
    ]
    attend_deps = ["confirm_appointment", "prepare_documents"]
    if journey.needs_transport:
        option = next(o for o in care_service.SERVICE_CATALOG if o["service_type"] == "cab")
        steps.append(
            {
                "step_key": "arrange_transport",
                "step_type": "transport",
                "title": f"Ride to {where}",
                "detail": f"Pickup around {_fmt_local(appt - TRANSPORT_LEAD if appt else None, tz)}. "
                "Booking happens only after you approve it.",
                "depends_on": ["confirm_appointment"],
                "requires_approval": True,
                "uses_provider": True,
                "is_simulated": True,
                "provider_name": option["provider_name"],
                "estimated_cost": option["estimated_cost"],
                "cancellation_policy": option["cancellation_policy"],
                "due_at": appt - TRANSPORT_LEAD if appt else None,
            }
        )
        attend_deps.append("arrange_transport")
    if journey.needs_companion:
        steps.append(
            {
                "step_key": "companion",
                "step_type": "companion",
                "title": f"Someone to accompany you to {where}",
                "detail": "Offered to an opted-in family member. They must accept explicitly.",
                "depends_on": ["confirm_appointment"],
                "due_at": appt - TRANSPORT_LEAD if appt else None,
            }
        )
        attend_deps.append("companion")
    steps.append(
        {
            "step_key": "attend",
            "step_type": "attend",
            "title": f"Attend {what.lower()}",
            "detail": "Mark done after the visit. SAATHI never marks this by itself.",
            "depends_on": attend_deps,
            "due_at": appt,
        }
    )
    steps.append(
        {
            "step_key": "follow_up",
            "step_type": "follow_up",
            "title": "Note down what to do next",
            "detail": "Write down what you were told at the visit (next visit date, papers to bring). Saved exactly as you type it.",
            "depends_on": ["attend"],
            "due_at": appt + timedelta(days=1) if appt else None,
        }
    )
    return steps


def _build_refill_steps(journey: CareJourney) -> list[dict[str, Any]]:
    med = journey.purpose or "your medicine"
    option = next(o for o in care_service.SERVICE_CATALOG if o["service_type"] == "pharmacy_delivery")
    now = _now()
    return [
        {
            "step_key": "confirm_medicine",
            "step_type": "confirmation",
            "title": f"Check {med} name & strength against your prescription",
            "detail": "SAATHI only repeats what you or your family entered. It does not give medical advice.",
        },
        {
            "step_key": "request_refill",
            "step_type": "transport",
            "title": f"Request refill of {med}",
            "detail": "Pharmacy request is sent only after you approve it.",
            "depends_on": ["confirm_medicine"],
            "requires_approval": True,
            "uses_provider": True,
            "is_simulated": True,
            "provider_name": option["provider_name"],
            "estimated_cost": option["estimated_cost"],
            "cancellation_policy": option["cancellation_policy"],
            "due_at": now + timedelta(days=1),
        },
        {
            "step_key": "receive_refill",
            "step_type": "refill_pickup",
            "title": "Receive medicine & check the strip",
            "detail": "Check it matches what you ordered before using it.",
            "depends_on": ["request_refill"],
            "due_at": now + timedelta(days=2),
        },
    ]


def _validate_create(data: JourneyCreate) -> None:
    errors: list[str] = []
    if data.journey_type == "appointment":
        if data.appointment_at is None:
            errors.append("appointment_at is required for an appointment journey")
        else:
            at = _utc(data.appointment_at)
            if at <= _now():
                errors.append("appointment_at must be in the future")
            elif at > _now() + timedelta(days=365):
                errors.append("appointment_at must be within one year")
        if not (data.location_name or "").strip():
            errors.append("location_name is required for an appointment journey")
    elif not (data.purpose or "").strip():
        errors.append("purpose (medicine name) is required for a refill journey")
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))


def create_journey(db: Session, owner: User, actor: User, actor_role: str, data: JourneyCreate) -> CareJourney:
    if data.idempotency_key:
        existing = (
            db.query(CareJourney)
            .filter(CareJourney.user_id == owner.id, CareJourney.idempotency_key == data.idempotency_key)
            .first()
        )
        if existing:
            return existing

    _validate_create(data)
    tz = _tz_for(owner)
    purpose = (data.purpose or "").strip() or None
    location = (data.location_name or "").strip() or None
    if data.journey_type == "appointment":
        title = f"{purpose or 'Appointment'} at {location}"
    else:
        title = f"Medicine refill: {purpose}"

    journey = CareJourney(
        user_id=owner.id,
        title=title[:200],
        journey_type=data.journey_type,
        request_text=data.request_text.strip(),
        status="active",
        appointment_at=_utc(data.appointment_at),
        location_name=location,
        purpose=purpose,
        needs_transport=data.needs_transport,
        needs_companion=data.needs_companion,
        extraction_source=data.extraction_source,
        idempotency_key=data.idempotency_key,
        created_by_user_id=actor.id,
    )
    db.add(journey)
    db.flush()

    specs = _build_appointment_steps(journey, tz) if data.journey_type == "appointment" else _build_refill_steps(journey)
    for idx, spec in enumerate(specs):
        requires_approval = spec.get("requires_approval", False)
        db.add(
            JourneyStep(
                journey_id=journey.id,
                step_key=spec["step_key"],
                step_type=spec["step_type"],
                title=spec["title"][:200],
                detail=spec.get("detail"),
                order_index=idx,
                depends_on=",".join(spec.get("depends_on", [])),
                status="awaiting_approval" if requires_approval else "proposed",
                requires_approval=requires_approval,
                uses_provider=spec.get("uses_provider", False),
                is_simulated=spec.get("is_simulated", False),
                due_at=spec.get("due_at"),
                provider_name=spec.get("provider_name"),
                estimated_cost=spec.get("estimated_cost"),
                cancellation_policy=spec.get("cancellation_policy"),
            )
        )
    db.commit()
    db.refresh(journey)

    # Low-risk, pre-authorized action: an in-app reminder. Verified because the record exists.
    if journey.appointment_at:
        remind_at = max(_utc(journey.appointment_at) - REMINDER_LEAD, _now() + timedelta(minutes=1))
        reminder = reminder_service.create_reminder(
            db,
            owner.id,
            ReminderCreate(
                title=f"Upcoming: {journey.title}"[:200],
                description=f"Care journey #{journey.id}. Leave in time for your appointment.",
                category="appointment",
                remind_at=remind_at,
            ),
        )
        journey.reminder_id = reminder.id
        db.commit()

    _audit(
        db, journey, actor, actor_role, "requested",
        f"Planned {journey.journey_type} journey from request ({journey.extraction_source} extraction)",
        steps=[s.step_key for s in journey.steps],
    )

    # Responsibility allocator: offer the companion step straight away if someone is eligible.
    for step in journey.steps:
        if step.step_type == "companion":
            candidates = suggest_candidates(db, journey, step)
            if candidates:
                _offer_step(db, journey, step, candidates[0]["member"], actor, actor_role, auto=True)
            else:
                _audit(db, journey, actor, actor_role, "allocation_pending",
                       "No opted-in family member with task consent is available for the companion step",
                       step_key=step.step_key)
    db.refresh(journey)
    return journey


# ======================================================================= responsibility allocator


def _member_load(db: Session, member_id: int) -> int:
    step_load = (
        db.query(JourneyStep)
        .filter(
            JourneyStep.owner_member_id == member_id,
            JourneyStep.owner_status.in_(("offered", "accepted")),
            JourneyStep.status.notin_(tuple(TERMINAL_STATES)),
        )
        .count()
    )
    task_load = (
        db.query(CareTask)
        .filter(
            CareTask.assigned_member_id == member_id,
            CareTask.assigned_status.in_(("offered", "accepted")),
            CareTask.status.notin_(("completed", "failed", "cancelled")),
        )
        .count()
    )
    return step_load + task_load


def _eligible_members(db: Session, owner_user_id: int) -> list[FamilyMember]:
    members = (
        db.query(FamilyMember)
        .filter(
            FamilyMember.owner_user_id == owner_user_id,
            FamilyMember.invite_status == "accepted",
            FamilyMember.revoked_at.is_(None),
        )
        .order_by(FamilyMember.escalation_order.asc(), FamilyMember.id.asc())
        .all()
    )
    # Only members the older adult has consented to share tasks with.
    return [m for m in members if any(p.data_scope == "tasks" and p.revoked_at is None for p in m.permissions)]


def suggest_candidates(db: Session, journey: CareJourney, step: JourneyStep) -> list[dict[str, Any]]:
    """Rank opted-in members using only what they declared (preferences) and visible workload. No location tracking."""
    declined = {int(x) for x in (step.declined_member_ids or "").split(",") if x}
    due = _utc(step.due_at) or _utc(journey.appointment_at)
    keywords = STEP_PREFERENCE_KEYWORDS.get(step.step_type, ())
    out: list[dict[str, Any]] = []
    for member in _eligible_members(db, journey.user_id):
        if member.id in declined:
            continue
        prefs = (member.availability_preferences or "").lower()
        score, reasons = 0, []
        if any(k in prefs for k in keywords):
            score += 3
            reasons.append("Said they prefer this kind of task")
        if due:
            local = due.astimezone(_tz_for(journey_owner(db, journey)))
            is_weekend = local.weekday() >= 5
            if ("weekend" in prefs and is_weekend) or ("weekday" in prefs and not is_weekend):
                score += 2
                reasons.append("Declared available on " + ("weekends" if is_weekend else "weekdays"))
            elif ("weekend" in prefs and not is_weekend) or ("weekday" in prefs and is_weekend):
                score -= 2
                reasons.append("Declared availability doesn't match this day")
        load = _member_load(db, member.id)
        score -= load
        reasons.append(f"{load} active task(s)")
        out.append(
            {
                "member": member,
                "family_member_id": member.id,
                "name": member.name,
                "relationship_label": member.relationship_label,
                "score": score,
                "active_load": load,
                "reasons": reasons,
                "order": member.escalation_order,
            }
        )
    out.sort(key=lambda c: (-c["score"], c["order"], c["family_member_id"]))
    return out


def journey_owner(db: Session, journey: CareJourney) -> User:
    return db.query(User).filter(User.id == journey.user_id).first()


def _offer_step(
    db: Session,
    journey: CareJourney,
    step: JourneyStep,
    member: FamilyMember,
    actor: Optional[User],
    actor_role: str,
    auto: bool = False,
) -> None:
    expires = _now() + OFFER_WINDOW
    due = _utc(step.due_at)
    if due and due - timedelta(hours=1) > _now():
        expires = min(expires, due - timedelta(hours=1))
    step.owner_member_id = member.id
    step.owner_status = "offered"
    step.offer_expires_at = expires
    db.commit()
    tz = _tz_for(journey_owner(db, journey))
    _notify_owner_and_member(
        db, journey,
        f"Can you help? {step.title}",
        f"{member.name} was asked to take '{step.title}' for {journey.title}. "
        f"Please accept or decline by {_fmt_local(expires, tz)}.",
        member,
    )
    _audit(
        db, journey, actor, actor_role, "offered",
        f"{'Suggested and offered' if auto else 'Offered'} '{step.title}' to {member.name} (explicit acceptance required)",
        step_key=step.step_key, family_member_id=member.id,
    )


def _reallocate(db: Session, journey: CareJourney, step: JourneyStep, actor: Optional[User], actor_role: str, why: str) -> None:
    """After a decline or timeout: offer to the next eligible person, else escalate to the older adult."""
    candidates = suggest_candidates(db, journey, step)
    if candidates:
        _offer_step(db, journey, step, candidates[0]["member"], actor, actor_role, auto=True)
        return
    step.owner_member_id = None
    step.owner_status = "unassigned"
    step.offer_expires_at = None
    db.commit()
    create_notification(
        db, journey.user_id,
        f"Nobody has accepted: {step.title}",
        f"{why} No other opted-in family member is available for '{step.title}'. "
        "You can invite someone, ask a trusted helper, or skip this step.",
        notification_type="system",
    )
    _audit(db, journey, actor, actor_role, "escalated", f"{why} No eligible member left; told the account owner",
           step_key=step.step_key)


def process_expired_offers(db: Session, owner_user_id: Optional[int] = None) -> int:
    """Timeout = decline. Called lazily on reads and periodically by the scheduler."""
    q = db.query(JourneyStep).filter(JourneyStep.owner_status == "offered", JourneyStep.offer_expires_at.isnot(None))
    if owner_user_id is not None:
        q = q.join(CareJourney).filter(CareJourney.user_id == owner_user_id)
    count = 0
    now = _now()
    for step in q.all():
        if _utc(step.offer_expires_at) > now or step.status in TERMINAL_STATES:
            continue
        member = db.query(FamilyMember).filter(FamilyMember.id == step.owner_member_id).first()
        name = member.name if member else "The offered member"
        step.declined_member_ids = ",".join(filter(None, [step.declined_member_ids, str(step.owner_member_id)]))
        db.commit()
        _reallocate(db, step.journey, step, None, "system", f"{name} did not respond in time.")
        count += 1
    return count


def workload_board(db: Session, owner_user_id: int) -> list[dict[str, Any]]:
    rows = []
    members = (
        db.query(FamilyMember)
        .filter(FamilyMember.owner_user_id == owner_user_id, FamilyMember.revoked_at.is_(None))
        .order_by(FamilyMember.escalation_order.asc())
        .all()
    )
    for m in members:
        steps = db.query(JourneyStep).filter(JourneyStep.owner_member_id == m.id).all()
        declined = db.query(JourneyStep).filter(JourneyStep.declined_member_ids.like(f"%{m.id}%")).all()
        declined_count = sum(1 for s in declined if str(m.id) in (s.declined_member_ids or "").split(","))
        rows.append(
            {
                "family_member_id": m.id,
                "name": m.name,
                "relationship_label": m.relationship_label,
                "availability_preferences": m.availability_preferences,
                "offered": sum(1 for s in steps if s.owner_status == "offered" and s.status not in TERMINAL_STATES),
                "accepted": sum(1 for s in steps if s.owner_status == "accepted" and s.status not in TERMINAL_STATES),
                "completed": sum(1 for s in steps if s.status == "completed"),
                "declined": declined_count,
            }
        )
    return rows


# ======================================================================= policy gate & verification ladder


def _blocked_by(journey: CareJourney, step: JourneyStep) -> list[str]:
    by_key = {s.step_key: s for s in journey.steps}
    return [k for k in _deps(step) if k in by_key and by_key[k].status not in DONE_STATES]


def _allowed_actions(journey: CareJourney, step: JourneyStep) -> list[str]:
    if journey.status == "cancelled":
        return []
    s = step.status
    if s in ("completed", "skipped", "cancelled"):
        return []
    if s == "failed":
        return ["retry", "skip"]
    actions: list[str] = []
    if s == "awaiting_approval":
        actions += ["approve", "reject"]
    if step.uses_provider and s == "approved":
        actions.append("submit")
    if step.uses_provider and s == "submitted":
        actions += ["simulate_provider_confirm", "simulate_provider_fail"] if step.is_simulated else []
    if step.step_type in ("companion", "refill_pickup", "transport") and not step.uses_provider:
        if step.owner_status in ("unassigned", "declined"):
            actions.append("offer")
        elif step.owner_status == "offered":
            actions += ["accept", "decline"]
    if _can_complete(journey, step)[0]:
        actions.append("complete")
    actions += ["fail", "skip"]
    return list(dict.fromkeys(actions))


def _can_complete(journey: CareJourney, step: JourneyStep, now: Optional[datetime] = None) -> tuple[bool, str]:
    now = now or _now()
    blocked = _blocked_by(journey, step)
    if blocked:
        return False, f"Waiting for: {', '.join(blocked)}"
    if step.requires_approval and step.status in ("proposed", "awaiting_approval"):
        return False, "Needs approval first"
    if step.uses_provider and step.status != "provider_confirmed":
        return False, "Provider has not confirmed yet — submitted is not the same as done"
    if step.step_type == "companion" and step.owner_status != "accepted":
        return False, "Nobody has accepted this yet"
    if step.step_type == "attend" and journey.appointment_at and now < _utc(journey.appointment_at) - timedelta(minutes=30):
        return False, "The appointment hasn't happened yet"
    return True, ""


def _waiting_on(journey: CareJourney, step: JourneyStep, member_names: dict[int, str]) -> Optional[str]:
    if step.status in TERMINAL_STATES:
        return None
    blocked = _blocked_by(journey, step)
    if blocked:
        return "Waiting for earlier steps"
    if step.status == "awaiting_approval":
        return "Waiting for your approval"
    if step.status == "approved" and step.uses_provider:
        return "Approved — ready to send to provider"
    if step.status == "submitted":
        return "Sent to provider — waiting for their confirmation"
    if step.owner_status == "offered":
        return f"Waiting for {member_names.get(step.owner_member_id, 'family member')} to accept"
    if step.step_type == "companion" and step.owner_status != "accepted":
        return "Needs someone to accept"
    ok, why = _can_complete(journey, step)
    return "Ready to mark done" if ok else why


def _exception_options(step: JourneyStep) -> list[str]:
    if step.status != "failed":
        return []
    if step.step_type == "transport":
        return ["Retry with the provider", "Offer the ride to a family member or approved helper", "Skip if you have your own transport"]
    if step.step_type == "companion":
        return ["Offer to another family member", "Ask a pre-approved neighbour/helper", "Skip and go with transport only"]
    return ["Retry this step", "Skip it if no longer needed"]


def _policy_check(journey: CareJourney, step: JourneyStep, action: str, actor_role: str, member_for_actor: Optional[FamilyMember]) -> None:
    """Deterministic gate: raises 409 with a human-readable reason when the action is not allowed now."""
    allowed = _allowed_actions(journey, step)
    if action not in allowed and action not in ("accept", "decline"):
        why = ""
        if action == "complete":
            why = _can_complete(journey, step)[1]
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{action}' is not allowed while this step is '{step.status}'. {why}".strip(),
        )
    if action in ("accept", "decline"):
        if step.owner_status != "offered":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="This step is not currently offered to anyone.")
        if actor_role == "family" and (member_for_actor is None or member_for_actor.id != step.owner_member_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only the person this step was offered to can respond.")


def _derive_status(journey: CareJourney) -> str:
    if journey.status == "cancelled":
        return "cancelled"
    states = [s.status for s in journey.steps]
    if not states or any(s not in TERMINAL_STATES for s in states):
        return "active"
    if all(s in DONE_STATES for s in states):
        return "completed"
    if any(s == "completed" for s in states):
        return "partially_completed"
    return "failed"


def apply_step_action(
    db: Session,
    journey: CareJourney,
    step: JourneyStep,
    action: str,
    actor: User,
    actor_role: str,
    member_for_actor: Optional[FamilyMember],
    note: Optional[str] = None,
    family_member_id: Optional[int] = None,
) -> CareJourney:
    _policy_check(journey, step, action, actor_role, member_for_actor)
    before = step.status
    who = f"{actor.full_name} ({'family' if actor_role == 'family' else 'self'})"
    member = db.query(FamilyMember).filter(FamilyMember.id == step.owner_member_id).first() if step.owner_member_id else None

    if action == "approve":
        step.status = "approved"
    elif action == "reject":
        step.status = "cancelled"
        step.failure_reason = note or "Rejected by approver"
    elif action == "submit":
        # Idempotent: a step that already has a provider reference is never re-submitted.
        if not step.provider_reference:
            step.provider_reference = f"SIM-{journey.id}-{step.id}" if step.is_simulated else None
        step.status = "submitted"
    elif action == "simulate_provider_confirm":
        step.status = "provider_confirmed"
        step.verification_note = "SIMULATED provider confirmation (no real booking was made)"
    elif action == "simulate_provider_fail":
        step.status = "failed"
        step.failure_reason = note or "SIMULATED: provider could not fulfil the request"
    elif action == "offer":
        if family_member_id is not None:
            target = next((m for m in _eligible_members(db, journey.user_id) if m.id == family_member_id), None)
            if target is None:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="That person hasn't opted in to help with tasks.")
        else:
            cands = suggest_candidates(db, journey, step)
            if not cands:
                raise HTTPException(status.HTTP_409_CONFLICT, detail="No opted-in family member is available. Invite someone first.")
            target = cands[0]["member"]
        _offer_step(db, journey, step, target, actor, actor_role)
    elif action == "accept":
        step.owner_status = "accepted"
        step.offer_expires_at = None
        if step.status == "proposed":
            step.status = "approved"
    elif action == "decline":
        step.declined_member_ids = ",".join(filter(None, [step.declined_member_ids, str(step.owner_member_id)]))
        db.commit()
        _reallocate(db, journey, step, actor, actor_role, f"{member.name if member else 'Member'} declined.")
    elif action == "complete":
        step.status = "completed"
        step.verified_by = who
        step.verification_note = note or step.verification_note
        step.needs_reconfirmation = False
    elif action == "fail":
        step.status = "failed"
        step.failure_reason = note or "Marked as failed"
    elif action == "skip":
        step.status = "skipped"
        step.verification_note = note or "Not needed"
    elif action == "retry":
        step.status = "awaiting_approval" if step.requires_approval else "proposed"
        step.failure_reason = None
        step.provider_reference = None

    journey.status = _derive_status(journey)
    db.commit()
    db.refresh(journey)

    if action in ("accept", "decline", "complete", "fail", "simulate_provider_fail"):
        verb = {
            "accept": "accepted",
            "decline": "declined",
            "complete": "completed",
            "fail": "failed",
            "simulate_provider_fail": "failed (simulated provider)",
        }[action]
        _notify_owner_and_member(db, journey, f"{step.title}: {verb}", f"{who} — '{step.title}' {verb}. {note or ''}".strip(), member)

    if action not in ("offer", "decline"):  # those two record their own audit entries
        _audit(
            db, journey, actor, actor_role, action,
            note or f"{step.title}: {before} -> {step.status}",
            step_key=step.step_key, previous_status=before, new_status=step.status,
            simulated=step.is_simulated or None,
        )
    return journey


# ======================================================================= recovery engine


def _impacts_for_reschedule(db: Session, journey: CareJourney, new_at: datetime, tz: ZoneInfo) -> list[dict[str, Any]]:
    old_at = _utc(journey.appointment_at)
    delta = new_at - old_at
    impacts: list[dict[str, Any]] = []
    members = {m.id: m.name for m in db.query(FamilyMember).filter(FamilyMember.owner_user_id == journey.user_id).all()}
    for step in journey.steps:
        if step.status in ("cancelled", "skipped"):
            continue
        new_due = _utc(step.due_at) + delta if step.due_at else None
        change = f"Due {_fmt_local(step.due_at, tz)} → {_fmt_local(new_due, tz)}" if new_due else "No time change"
        effect = "Time shifts only"
        if step.step_type == "confirmation" and step.status == "completed":
            effect = "Clinic confirmed the old time — needs to be re-confirmed for the new time"
        elif step.step_type == "transport" and step.status in ("approved", "submitted", "provider_confirmed"):
            effect = "Existing ride is for the old pickup — cancel it and re-approve a new booking"
        elif step.step_type == "transport":
            effect = "Pickup time moves; still needs your approval before booking"
        elif step.step_type == "companion" and step.owner_status == "accepted":
            effect = f"Ask {members.get(step.owner_member_id, 'the helper')} to re-confirm they can make the new time"
        elif step.step_type == "companion" and step.owner_status == "offered":
            effect = f"Offer to {members.get(step.owner_member_id, 'the helper')} is updated with the new time"
        elif step.status == "completed":
            effect = "Already done — no change needed"
            change = "—"
        impacts.append({"step_key": step.step_key, "title": step.title, "change": change, "effect": effect})
    if journey.reminder_id:
        new_remind = max(new_at - REMINDER_LEAD, _now() + timedelta(minutes=1))
        impacts.append(
            {
                "step_key": "reminder",
                "title": "Appointment reminder",
                "change": f"Reminder moves to {_fmt_local(new_remind, tz)}",
                "effect": "Rescheduled automatically once you apply",
            }
        )
    return impacts


def propose_reschedule(db: Session, journey: CareJourney, new_at: datetime, actor: User, actor_role: str, reason: Optional[str]) -> CareJourney:
    if journey.journey_type != "appointment" or not journey.appointment_at:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Only appointment journeys can be rescheduled.")
    if journey.status in ("completed", "cancelled"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Journey is already {journey.status}.")
    new_at = _utc(new_at)
    if new_at <= _now():
        raise HTTPException(422, detail="New time must be in the future.")
    if new_at > _now() + timedelta(days=365):
        raise HTTPException(422, detail="New time must be within one year.")
    if new_at == _utc(journey.appointment_at):
        raise HTTPException(422, detail="That's the same time as now.")

    tz = _tz_for(journey_owner(db, journey))
    for p in journey.proposals:
        if p.status == "pending":
            p.status = "superseded"
            p.decided_at = _now()
    proposal = JourneyChangeProposal(
        journey_id=journey.id,
        change_type="reschedule",
        old_value=_utc(journey.appointment_at).isoformat(),
        new_value=new_at.isoformat(),
        impacts_json=json.dumps(_impacts_for_reschedule(db, journey, new_at, tz)),
        proposed_by=actor.full_name,
    )
    db.add(proposal)
    db.commit()
    db.refresh(journey)
    _audit(db, journey, actor, actor_role, "change_proposed",
           reason or f"Appointment moved to {_fmt_local(new_at, tz)} — plan update proposed, nothing changed yet",
           proposal_id=proposal.id)
    create_notification(
        db, journey.user_id, f"Plan update needs your OK: {journey.title}",
        f"The appointment time changed to {_fmt_local(new_at, tz)}. Review the {len(json.loads(proposal.impacts_json))} "
        "affected items and apply when ready.",
        notification_type="system",
    )
    return journey


def decide_proposal(db: Session, journey: CareJourney, proposal: JourneyChangeProposal, decision: str, actor: User, actor_role: str) -> CareJourney:
    if proposal.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Proposal is already {proposal.status}.")
    proposal.decided_by = actor.full_name
    proposal.decided_at = _now()
    if decision == "reject":
        proposal.status = "rejected"
        db.commit()
        _audit(db, journey, actor, actor_role, "change_rejected", "Plan update rejected; original plan kept", proposal_id=proposal.id)
        db.refresh(journey)
        return journey

    new_at = _utc(datetime.fromisoformat(proposal.new_value))
    if new_at <= _now():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="The proposed time has already passed. Propose a new time.")
    delta = new_at - _utc(journey.appointment_at)
    tz = _tz_for(journey_owner(db, journey))
    to_notify: list[tuple[FamilyMember, JourneyStep]] = []

    for step in journey.steps:
        if step.status in ("cancelled", "skipped"):
            continue
        if step.due_at:
            step.due_at = _utc(step.due_at) + delta
        if step.step_type == "confirmation" and step.status == "completed":
            step.status = "proposed"
            step.needs_reconfirmation = True
            step.verified_by = None
        elif step.step_type == "transport" and step.status in ("approved", "submitted", "provider_confirmed"):
            if step.provider_reference:
                step.verification_note = f"SIMULATED cancellation of {step.provider_reference} (old pickup time)"
            step.status = "awaiting_approval"
            step.provider_reference = None
            step.needs_reconfirmation = True
        elif step.step_type == "companion" and step.owner_status in ("accepted", "offered") and step.owner_member_id:
            member = db.query(FamilyMember).filter(FamilyMember.id == step.owner_member_id).first()
            step.owner_status = "offered"
            step.status = "proposed"
            step.offer_expires_at = min(_now() + OFFER_WINDOW, max(new_at - timedelta(hours=1), _now() + timedelta(minutes=30)))
            step.needs_reconfirmation = True
            if member:
                to_notify.append((member, step))
        if step.step_type == "transport":
            step.detail = f"Pickup around {_fmt_local(new_at - TRANSPORT_LEAD, tz)}. Booking happens only after you approve it."
        if step.step_type == "confirmation" and journey.journey_type == "appointment":
            step.detail = f"Call {journey.location_name or 'the clinic'} to confirm the slot on {_fmt_local(new_at, tz)}. Mark done once the clinic confirms."

    journey.appointment_at = new_at
    proposal.status = "applied"
    journey.status = _derive_status(journey)
    db.commit()

    if journey.reminder_id:
        reminder = db.query(Reminder).filter(Reminder.id == journey.reminder_id).first()
        if reminder and not reminder.is_completed:
            reminder_service.update_reminder(
                db, reminder, ReminderUpdate(remind_at=max(new_at - REMINDER_LEAD, _now() + timedelta(minutes=1)))
            )

    for member, step in to_notify:
        _notify_owner_and_member(
            db, journey, f"Time changed — can you still make it? {step.title}",
            f"{journey.title} moved to {_fmt_local(new_at, tz)}. {member.name}, please re-confirm.", member,
        )
    _audit(db, journey, actor, actor_role, "change_applied",
           f"Applied plan update: appointment now {_fmt_local(new_at, tz)}", proposal_id=proposal.id)
    db.refresh(journey)
    return journey


def cancel_journey(db: Session, journey: CareJourney, actor: User, actor_role: str, reason: Optional[str]) -> CareJourney:
    if journey.status in ("completed", "cancelled"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Journey is already {journey.status}.")
    for step in journey.steps:
        if step.status not in TERMINAL_STATES:
            if step.provider_reference:
                step.verification_note = f"SIMULATED cancellation of {step.provider_reference}"
            step.status = "cancelled"
            step.offer_expires_at = None
    journey.status = "cancelled"
    db.commit()
    if journey.reminder_id:
        reminder = db.query(Reminder).filter(Reminder.id == journey.reminder_id).first()
        if reminder and not reminder.is_completed:
            reminder_service.toggle_complete_reminder(db, reminder, completed=True)
    _audit(db, journey, actor, actor_role, "cancelled", reason or "Journey cancelled")
    db.refresh(journey)
    return journey


# ======================================================================= read models


def list_journeys(db: Session, owner_user_id: int) -> list[CareJourney]:
    process_expired_offers(db, owner_user_id)
    return (
        db.query(CareJourney)
        .filter(CareJourney.user_id == owner_user_id, CareJourney.journey_type.in_(("appointment", "refill")))
        .order_by(CareJourney.created_at.desc(), CareJourney.id.desc())
        .all()
    )


def get_journey(db: Session, owner_user_id: int, journey_id: int) -> CareJourney:
    process_expired_offers(db, owner_user_id)
    journey = db.query(CareJourney).filter(CareJourney.id == journey_id, CareJourney.user_id == owner_user_id).first()
    if not journey:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Care journey not found.")
    return journey


def get_step(journey: CareJourney, step_id: int) -> JourneyStep:
    step = next((s for s in journey.steps if s.id == step_id), None)
    if not step:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Step not found in this journey.")
    return step


def serialize_journey(db: Session, journey: CareJourney) -> dict[str, Any]:
    member_names = {
        m.id: m.name for m in db.query(FamilyMember).filter(FamilyMember.owner_user_id == journey.user_id).all()
    }
    steps_out = []
    next_action: Optional[str] = None
    for step in journey.steps:
        waiting = _waiting_on(journey, step, member_names)
        if next_action is None and waiting and waiting != "Waiting for earlier steps":
            next_action = f"{step.title}: {waiting}"
        steps_out.append(
            {
                "id": step.id,
                "step_key": step.step_key,
                "step_type": step.step_type,
                "title": step.title,
                "detail": step.detail,
                "order_index": step.order_index,
                "depends_on": _deps(step),
                "blocked_by": _blocked_by(journey, step),
                "status": step.status,
                "requires_approval": step.requires_approval,
                "uses_provider": step.uses_provider,
                "is_simulated": step.is_simulated,
                "due_at": _utc(step.due_at),
                "owner_member_id": step.owner_member_id,
                "owner_name": member_names.get(step.owner_member_id) if step.owner_member_id else None,
                "owner_status": step.owner_status,
                "offer_expires_at": _utc(step.offer_expires_at),
                "provider_name": step.provider_name,
                "provider_reference": step.provider_reference,
                "estimated_cost": step.estimated_cost,
                "cancellation_policy": step.cancellation_policy,
                "verified_by": step.verified_by,
                "verification_note": step.verification_note,
                "failure_reason": step.failure_reason,
                "needs_reconfirmation": step.needs_reconfirmation,
                "allowed_actions": _allowed_actions(journey, step),
                "waiting_on": waiting,
                "exception_options": _exception_options(step),
            }
        )
    counts = {k: 0 for k in ("total", "completed", "skipped", "failed", "pending")}
    for s in journey.steps:
        counts["total"] += 1
        if s.status in ("completed", "skipped", "failed"):
            counts[s.status] += 1
        elif s.status != "cancelled":
            counts["pending"] += 1
    return {
        "id": journey.id,
        "user_id": journey.user_id,
        "title": journey.title,
        "journey_type": journey.journey_type,
        "request_text": journey.request_text,
        "status": journey.status,
        "appointment_at": _utc(journey.appointment_at),
        "location_name": journey.location_name,
        "purpose": journey.purpose,
        "needs_transport": journey.needs_transport,
        "needs_companion": journey.needs_companion,
        "extraction_source": journey.extraction_source,
        "reminder_id": journey.reminder_id,
        "progress": counts,
        "next_action": next_action if journey.status == "active" else None,
        "steps": steps_out,
        "proposals": [
            {
                "id": p.id,
                "change_type": p.change_type,
                "old_value": p.old_value,
                "new_value": p.new_value,
                "impacts": json.loads(p.impacts_json or "[]"),
                "status": p.status,
                "proposed_by": p.proposed_by,
                "decided_by": p.decided_by,
                "created_at": _utc(p.created_at),
                "decided_at": _utc(p.decided_at),
            }
            for p in journey.proposals
        ],
        "created_at": _utc(journey.created_at),
        "updated_at": _utc(journey.updated_at),
    }
