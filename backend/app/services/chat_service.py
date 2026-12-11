"""Chat orchestration service connecting backend DB state with SAATHI AI multi-agent system."""

from __future__ import annotations

import json
import logging
import threading
import time
from datetime import date, datetime, timezone
from typing import Any, AsyncIterator, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from agents.main_agent import MainAgent, needs_specialist_routing
from agents.schemas.agent_schemas import AgentAction, ExecutedActionResult, MainAgentResponse
from agents.tools.gemini_client import gemini_client
from backend.app.config import get_settings
from backend.app.models.chat import ChatMessage
from backend.app.models.user import User
from backend.app.schemas.chat import (
    ChatActionOut,
    ChatConfirmRequest,
    ChatMessageOut,
    ChatResponseOut,
    ProposedActionItem,
)
from backend.app.schemas.household import (
    HouseholdTaskCreate,
    HouseholdTaskUpdate,
    ShoppingItemCreate,
    ShoppingItemUpdate,
)
from backend.app.schemas.reminder import ReminderCreate
from backend.app.schemas.routine import RoutineCreate
from backend.app.schemas.safety import SafetyCheckinCreate, TrustedContactCreate
from backend.app.schemas.social import SocialReminderCreate
from backend.app.services import (
    household_service,
    reminder_service,
    routine_service,
    safety_service,
    social_service,
)

logger = logging.getLogger("saathi.chat_service")

_INFLIGHT_LOCK = threading.Lock()
_INFLIGHT_REQUESTS: set[tuple[int, str]] = set()


def _get_zone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo("UTC")


def _parse_local_datetime(dt_str: str, tz_name: str) -> datetime:
    parsed = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_get_zone(tz_name))
    return parsed.astimezone(timezone.utc)


def _sync_gemini_settings() -> None:
    settings = get_settings()
    gemini_client.refresh_config(
        api_key=settings.GEMINI_API_KEY,
        model_name=settings.GEMINI_MODEL,
    )


def _build_user_context(db: Session, user: User, lightweight: bool = False) -> dict[str, Any]:
    settings = get_settings()
    tz_name = user.profile.timezone if user.profile and user.profile.timezone else settings.TIMEZONE
    local_now = datetime.now(_get_zone(tz_name))

    recent_chat = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.desc())
        .limit(4)
        .all()
    )
    recent_chat.reverse()

    base_context: dict[str, Any] = {
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "preferred_language": user.profile.preferred_language if user.profile else "en",
            "timezone": tz_name,
        },
        "timezone": tz_name,
        "current_datetime": local_now.isoformat(timespec="seconds"),
        "current_date": local_now.date().isoformat(),
        "chat_history": [{"role": m.role, "content": m.content} for m in recent_chat],
    }
    if lightweight:
        base_context["summary"] = {}
        return base_context

    reminders = reminder_service.list_reminders(db, user.id)
    routines = routine_service.list_routine_tasks(db, user.id)
    household_tasks = household_service.list_household_tasks(db, user.id)
    shopping_items = household_service.list_shopping_items(db, user.id)
    checkins = safety_service.list_checkins(db, user.id)
    contacts = safety_service.list_trusted_contacts(db, user.id)
    social_reminders = social_service.list_social_reminders(db, user.id)

    base_context.update(
        {
            "reminders": [
                {
                    "id": r.id,
                    "title": r.title,
                    "category": r.category,
                    "remind_at": r.remind_at.isoformat(),
                    "is_completed": r.is_completed,
                    "is_recurring": r.is_recurring,
                }
                for r in reminders[:15]
            ],
            "routine_tasks": [
                {
                    "id": t.id,
                    "title": t.title,
                    "routine_type": t.routine_type,
                    "scheduled_time": t.scheduled_time,
                    "is_completed": t.is_completed,
                }
                for t in routines[:20]
            ],
            "household_tasks": [
                {
                    "id": h.id,
                    "title": h.title,
                    "category": h.category,
                    "due_date": h.due_date.isoformat() if h.due_date else None,
                    "is_completed": h.is_completed,
                }
                for h in household_tasks[:15]
            ],
            "shopping_items": [
                {
                    "id": s.id,
                    "name": s.name,
                    "quantity": s.quantity,
                    "is_purchased": s.is_purchased,
                }
                for s in shopping_items[:20]
            ],
            "safety_checkins": [
                {
                    "id": c.id,
                    "label": c.label,
                    "status": c.status,
                    "scheduled_at": c.scheduled_at.isoformat(),
                    "is_test_mode": c.is_test_mode,
                }
                for c in checkins[:10]
            ],
            "trusted_contacts": [
                {
                    "id": tc.id,
                    "name": tc.name,
                    "relationship_label": tc.relationship_label,
                    "notify_consent": tc.notify_consent,
                }
                for tc in contacts[:10]
            ],
            "social_reminders": [
                {
                    "id": sr.id,
                    "contact_name": sr.contact_name,
                    "occasion_type": sr.occasion_type,
                    "title": sr.title,
                    "event_date": sr.event_date.isoformat(),
                    "is_completed": sr.is_completed,
                }
                for sr in social_reminders[:15]
            ],
            "summary": {
                "upcoming_reminders": sum(1 for r in reminders if not r.is_completed),
                "pending_routines": sum(1 for t in routines if not t.is_completed),
                "pending_household_tasks": sum(1 for h in household_tasks if not h.is_completed),
                "shopping_items_remaining": sum(1 for s in shopping_items if not s.is_purchased),
                "pending_safety_checkins": sum(1 for c in checkins if c.status in ("pending", "test")),
                "upcoming_social_reminders": sum(1 for sr in social_reminders if not sr.is_completed),
            },
        }
    )
    return base_context


def _execute_action(db: Session, user: User, action: AgentAction, tz_name: str) -> ExecutedActionResult:
    p = action.payload
    try:
        if action.action_type == "create_reminder":
            remind_dt = _parse_local_datetime(str(p["remind_at"]), tz_name)
            created = reminder_service.create_reminder(
                db,
                user.id,
                ReminderCreate(
                    title=str(p["title"]),
                    description=p.get("description"),
                    category=p.get("category", "general"),
                    remind_at=remind_dt,
                    is_recurring=bool(p.get("is_recurring", False)),
                    recurrence_pattern=p.get("recurrence_pattern"),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Created {created.category} reminder '{created.title}'",
                record_id=created.id,
                data={"id": created.id, "title": created.title, "remind_at": created.remind_at.isoformat()},
            )

        if action.action_type == "complete_reminder":
            target = None
            if p.get("reminder_id"):
                target = reminder_service.get_reminder(db, user.id, int(p["reminder_id"]))
            if target is None and p.get("title_match"):
                needle = str(p["title_match"]).lower()
                for rem in reminder_service.list_reminders(db, user.id, status_filter="upcoming"):
                    if needle in rem.title.lower():
                        target = rem
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="Could not find a matching upcoming reminder to complete.",
                )
            updated = reminder_service.toggle_complete_reminder(db, target, completed=True)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Marked reminder '{updated.title}' as completed",
                record_id=updated.id,
            )

        if action.action_type == "list_reminders":
            items = reminder_service.list_reminders(db, user.id, status_filter=p.get("status"))
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Retrieved {len(items)} reminder(s)",
                data={"count": len(items)},
            )

        if action.action_type == "create_routine_task":
            created = routine_service.create_routine_task(
                db,
                user.id,
                RoutineCreate(
                    title=str(p["title"]),
                    description=p.get("description"),
                    routine_type=p.get("routine_type", "daily"),
                    scheduled_time=p.get("scheduled_time"),
                    is_recurring=bool(p.get("is_recurring", True)),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Added '{created.title}' to {created.routine_type} routine",
                record_id=created.id,
                data={"id": created.id, "title": created.title, "routine_type": created.routine_type},
            )

        if action.action_type == "complete_routine_task":
            target = None
            if p.get("task_id"):
                target = routine_service.get_routine_task(db, user.id, int(p["task_id"]))
            if target is None and p.get("title_match"):
                needle = str(p["title_match"]).lower()
                for task in routine_service.list_routine_tasks(db, user.id):
                    if needle in task.title.lower() and not task.is_completed:
                        target = task
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="Could not find a matching routine task to complete.",
                )
            updated = routine_service.toggle_complete_routine(db, target, completed=True)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Completed routine task '{updated.title}'",
                record_id=updated.id,
            )

        if action.action_type == "list_routine_tasks":
            items = routine_service.list_routine_tasks(db, user.id, routine_type=p.get("routine_type"))
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Retrieved {len(items)} routine task(s)",
                data={"count": len(items)},
            )

        if action.action_type == "add_shopping_item":
            created = household_service.create_shopping_item(
                db,
                user.id,
                ShoppingItemCreate(
                    name=str(p["name"]),
                    quantity=str(p.get("quantity") or "1"),
                    category=str(p.get("category") or "groceries"),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Added '{created.name}' ({created.quantity}) to shopping list",
                record_id=created.id,
            )

        if action.action_type == "remove_shopping_item":
            target = None
            if p.get("item_id"):
                target = household_service.get_shopping_item(db, user.id, int(p["item_id"]))
            if target is None and p.get("name_match"):
                needle = str(p["name_match"]).lower()
                for item in household_service.list_shopping_items(db, user.id):
                    if needle in item.name.lower():
                        target = item
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="Could not find that item on your shopping list.",
                )
            name = target.name
            item_id = target.id
            household_service.delete_shopping_item(db, target)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Removed '{name}' from shopping list",
                record_id=item_id,
            )

        if action.action_type == "toggle_shopping_item":
            target = None
            if p.get("item_id"):
                target = household_service.get_shopping_item(db, user.id, int(p["item_id"]))
            if target is None and p.get("name_match"):
                needle = str(p["name_match"]).lower()
                for item in household_service.list_shopping_items(db, user.id):
                    if needle in item.name.lower():
                        target = item
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="Could not find that shopping item to update.",
                )
            updated = household_service.update_shopping_item(
                db, target, ShoppingItemUpdate(is_purchased=bool(p.get("purchased", True)))
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Updated '{updated.name}' purchased={updated.is_purchased}",
                record_id=updated.id,
            )

        if action.action_type == "create_household_task":
            parsed_due = date.fromisoformat(p["due_date"]) if p.get("due_date") else None
            created = household_service.create_household_task(
                db,
                user.id,
                HouseholdTaskCreate(
                    title=str(p["title"]),
                    category=p.get("category", "chore"),
                    due_date=parsed_due,
                    is_recurring=bool(p.get("is_recurring", False)),
                    recurrence_pattern=p.get("recurrence_pattern"),
                    notes=p.get("notes"),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Created household {created.category} '{created.title}'",
                record_id=created.id,
            )

        if action.action_type == "complete_household_task":
            target = None
            if p.get("task_id"):
                target = household_service.get_household_task(db, user.id, int(p["task_id"]))
            if target is None and p.get("title_match"):
                needle = str(p["title_match"]).lower()
                for task in household_service.list_household_tasks(db, user.id):
                    if needle in task.title.lower() and not task.is_completed:
                        target = task
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="Could not find a matching household task to complete.",
                )
            updated = household_service.update_household_task(
                db, target, HouseholdTaskUpdate(is_completed=True)
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Completed household task '{updated.title}'",
                record_id=updated.id,
            )

        if action.action_type == "list_household":
            tasks = household_service.list_household_tasks(db, user.id)
            items = household_service.list_shopping_items(db, user.id)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Retrieved {len(tasks)} household task(s) and {len(items)} shopping item(s)",
            )

        if action.action_type == "create_safety_checkin":
            sched_dt = _parse_local_datetime(str(p["scheduled_at"]), tz_name)
            created = safety_service.create_checkin(
                db,
                user.id,
                SafetyCheckinCreate(
                    label=str(p.get("label") or "Daily Check-in"),
                    scheduled_at=sched_dt,
                    grace_period_minutes=int(p.get("grace_period_minutes", 30)),
                    is_test_mode=bool(p.get("is_test_mode", False)),
                    notes=p.get("notes"),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Scheduled {'TEST MODE ' if created.is_test_mode else ''}safety check-in '{created.label}'",
                record_id=created.id,
            )

        if action.action_type == "confirm_safety_checkin":
            target = None
            if p.get("checkin_id"):
                target = safety_service.get_checkin(db, user.id, int(p["checkin_id"]))
            if target is None:
                for chk in safety_service.list_checkins(db, user.id):
                    if chk.status in ("pending", "test"):
                        target = chk
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="No pending safety check-in found to confirm.",
                )
            confirmed = safety_service.confirm_checkin(db, target)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Confirmed safety check-in '{confirmed.label}'",
                record_id=confirmed.id,
            )

        if action.action_type == "list_safety_checkins":
            rows = safety_service.list_checkins(db, user.id)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Retrieved {len(rows)} safety check-in(s)",
                data={"count": len(rows)},
            )

        if action.action_type == "add_trusted_contact":
            created = safety_service.create_trusted_contact(
                db,
                user.id,
                TrustedContactCreate(
                    name=str(p["name"]),
                    relationship_label=p.get("relationship_label"),
                    phone=p.get("phone"),
                    email=p.get("email"),
                    notify_consent=bool(p.get("notify_consent", False)),
                    is_primary=bool(p.get("is_primary", False)),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Added trusted contact '{created.name}' (consent={created.notify_consent})",
                record_id=created.id,
            )

        if action.action_type == "create_social_reminder":
            ev_date = date.fromisoformat(str(p["event_date"]))
            created = social_service.create_social_reminder(
                db,
                user.id,
                SocialReminderCreate(
                    contact_name=str(p["contact_name"]),
                    occasion_type=p.get("occasion_type", "call"),
                    title=str(p["title"]),
                    event_date=ev_date,
                    is_recurring_yearly=bool(p.get("is_recurring_yearly", False)),
                    notes=p.get("notes"),
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Created social reminder '{created.title}' for {created.contact_name}",
                record_id=created.id,
            )

        if action.action_type == "list_social_reminders":
            rows = social_service.list_social_reminders(db, user.id)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Retrieved {len(rows)} social reminder(s)",
                data={"count": len(rows)},
            )

        return ExecutedActionResult(
            action_type=action.action_type,
            agent=action.agent,
            success=False,
            message=f"Unsupported action type: {action.action_type}",
        )
    except Exception as exc:
        logger.exception("Action execution failed (%s): %s", action.action_type, exc)
        return ExecutedActionResult(
            action_type=action.action_type,
            agent=action.agent,
            success=False,
            message=f"Could not complete {action.action_type}: {exc}",
        )


def _to_chat_out(msg: ChatMessage) -> ChatMessageOut:
    agents = json.loads(msg.agents_used) if msg.agents_used else []
    actions_raw = json.loads(msg.actions_json) if msg.actions_json else []
    return ChatMessageOut(
        id=msg.id,
        role=msg.role,
        content=msg.content,
        agents_used=agents,
        actions=[ChatActionOut(**a) for a in actions_raw],
        created_at=msg.created_at,
    )


def get_chat_history(db: Session, user_id: int, limit: int = 50) -> list[ChatMessageOut]:
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [_to_chat_out(r) for r in rows]


WRITE_ACTION_TYPES = {
    "create_reminder",
    "create_routine_task",
    "add_shopping_item",
    "remove_shopping_item",
    "create_household_task",
    "create_safety_checkin",
    "add_trusted_contact",
    "create_social_reminder",
}


def _describe_action_for_confirmation(action: AgentAction, lang: str = "en") -> str:
    """Repeat exact dates, times, addresses/notes, and contact names clearly before saving."""
    p = action.payload
    if action.action_type == "create_reminder":
        details = [f"Reminder: '{p.get('title')}'", f"Time: {p.get('remind_at')}"]
        if p.get("category"):
            details.append(f"Category: {p.get('category')}")
        if p.get("description"):
            details.append(f"Details/Address: {p.get('description')}")
        return " | ".join(details)
    if action.action_type == "create_routine_task":
        return f"Routine ({p.get('routine_type', 'daily')}): '{p.get('title')}' at {p.get('scheduled_time') or 'flexible time'}"
    if action.action_type == "add_shopping_item":
        return f"Shopping Item: '{p.get('name')}' (Qty: {p.get('quantity') or '1'})"
    if action.action_type == "create_household_task":
        due = f", Due date: {p.get('due_date')}" if p.get("due_date") else ""
        notes = f", Details: {p.get('notes')}" if p.get("notes") else ""
        return f"Household {p.get('category', 'chore')}: '{p.get('title')}'{due}{notes}"
    if action.action_type == "create_safety_checkin":
        mode = " [TEST MODE]" if p.get("is_test_mode") else ""
        return f"Safety Check-in{mode}: '{p.get('label')}' at {p.get('scheduled_at')} (Grace: {p.get('grace_period_minutes', 30)} min)"
    if action.action_type == "add_trusted_contact":
        return (
            f"Trusted Contact: '{p.get('name')}'"
            + (f" ({p.get('relationship_label')})" if p.get("relationship_label") else "")
            + (f", Phone: {p.get('phone')}" if p.get("phone") else "")
            + (f", Email: {p.get('email')}" if p.get("email") else "")
        )
    if action.action_type == "create_social_reminder":
        return f"Social Reminder: '{p.get('title')}' for contact '{p.get('contact_name')}' on Date: {p.get('event_date')}"
    return action.summary or action.action_type


def _acquire_inflight_guard(user_id: int, clean_text: str) -> tuple[int, str]:
    key = (user_id, clean_text.lower())
    with _INFLIGHT_LOCK:
        if key in _INFLIGHT_REQUESTS:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This message is already being processed. Please wait a moment.",
            )
        _INFLIGHT_REQUESTS.add(key)
    return key


def _release_inflight_guard(key: tuple[int, str]) -> None:
    with _INFLIGHT_LOCK:
        _INFLIGHT_REQUESTS.discard(key)


def _finalize_and_save_chat(
    db: Session,
    user: User,
    user_msg: ChatMessage,
    message_text: str,
    context: dict[str, Any],
    main_agent: MainAgent,
    plan: Any,
    orchestrator_result: Any,
    early_response: Any,
    require_confirmation: bool,
    started_at: float,
) -> ChatResponseOut:
    if early_response is not None:
        final_response = early_response
        proposed_items: list[ProposedActionItem] = []
        pending_confirmation = False
        confirmation_prompt = None
    else:
        assert orchestrator_result is not None
        resp_lang = plan.response_language if plan else "en"
        write_actions = [a for a in orchestrator_result.proposed_actions if a.action_type in WRITE_ACTION_TYPES]

        if require_confirmation and write_actions:
            proposed_items = [
                ProposedActionItem(
                    action_type=a.action_type,
                    agent=a.agent,
                    payload=a.payload,
                    summary=a.summary,
                    confirmation_text=_describe_action_for_confirmation(a, resp_lang),
                )
                for a in orchestrator_result.proposed_actions
            ]
            lines = [f"• {item.confirmation_text}" for item in proposed_items]
            if resp_lang == "te":
                confirmation_prompt = (
                    "సేవ్ చేయడానికి ముందు దయచేసి ఈ వివరాలను నిర్ధారించండి:\n"
                    + "\n".join(lines)
                    + "\n\nనిర్ధారించడానికి 'Confirm & Save' నొక్కండి, మార్చడానికి 'Edit' నొక్కండి, లేదా రద్దు చేయడానికి 'Cancel' నొక్కండి."
                )
            else:
                confirmation_prompt = (
                    "Please confirm these details before I save them:\n"
                    + "\n".join(lines)
                    + "\n\nChoose Confirm & Save, Correct details, or Cancel."
                )

            agents_used_list = ["main", *orchestrator_result.agents_invoked]
            assistant_msg = ChatMessage(
                user_id=user.id,
                role="assistant",
                content=confirmation_prompt,
                agents_used=json.dumps(agents_used_list),
                actions_json=json.dumps([]),
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(assistant_msg)

            latency_ms = round((time.perf_counter() - started_at) * 1000)
            logger.info("Chat confirmation proposed in %d ms (user_id=%s)", latency_ms, user.id)
            return ChatResponseOut(
                user_message=_to_chat_out(user_msg),
                assistant_message=_to_chat_out(assistant_msg),
                response_language=resp_lang,
                ai_configured=True,
                needs_clarification=False,
                pending_confirmation=True,
                confirmation_prompt=confirmation_prompt,
                proposed_actions=proposed_items,
                agents_used=agents_used_list,
                executed_actions=[],
                latency_ms=latency_ms,
                error=None,
            )

        tz_name = context["timezone"]
        executed = [
            _execute_action(db, user, action, tz_name)
            for action in orchestrator_result.proposed_actions
        ]
        final_response = main_agent.finalize_response(
            message_text.strip(),
            orchestrator_result,
            executed,
            response_language=resp_lang,
        )
        proposed_items = []
        pending_confirmation = False
        confirmation_prompt = None

    executed_dicts = [a.model_dump() for a in final_response.executed_actions]
    assistant_msg = ChatMessage(
        user_id=user.id,
        role="assistant",
        content=final_response.reply,
        agents_used=json.dumps(list(final_response.agents_used)),
        actions_json=json.dumps(executed_dicts),
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    latency_ms = round((time.perf_counter() - started_at) * 1000)
    logger.info(
        "Chat response completed in %d ms (user_id=%s agents=%s)",
        latency_ms,
        user.id,
        list(final_response.agents_used),
    )
    return ChatResponseOut(
        user_message=_to_chat_out(user_msg),
        assistant_message=_to_chat_out(assistant_msg),
        response_language=final_response.response_language,
        ai_configured=final_response.ai_configured,
        needs_clarification=final_response.needs_clarification,
        pending_confirmation=pending_confirmation,
        confirmation_prompt=confirmation_prompt,
        proposed_actions=proposed_items,
        agents_used=list(final_response.agents_used),
        executed_actions=[ChatActionOut(**a) for a in executed_dicts],
        latency_ms=latency_ms,
        error=final_response.error,
    )


def process_chat_message(
    db: Session,
    user: User,
    message_text: str,
    agent_instance: Optional[MainAgent] = None,
    require_confirmation: bool = False,
) -> ChatResponseOut:
    t0 = time.perf_counter()
    clean_text = message_text.strip()
    guard_key = _acquire_inflight_guard(user.id, clean_text)
    try:
        _sync_gemini_settings()
        main_agent = agent_instance or MainAgent()
        lightweight = agent_instance is None and not needs_specialist_routing(clean_text)
        context = _build_user_context(db, user, lightweight=lightweight)

        user_msg = ChatMessage(user_id=user.id, role="user", content=clean_text)
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        plan, orchestrator_result, early_response = main_agent.plan_and_delegate(clean_text, context)
        return _finalize_and_save_chat(
            db, user, user_msg, clean_text, context, main_agent,
            plan, orchestrator_result, early_response, require_confirmation, t0,
        )
    finally:
        _release_inflight_guard(guard_key)


async def process_chat_message_async(
    db: Session,
    user: User,
    message_text: str,
    agent_instance: Optional[MainAgent] = None,
    require_confirmation: bool = False,
) -> ChatResponseOut:
    t0 = time.perf_counter()
    clean_text = message_text.strip()
    guard_key = _acquire_inflight_guard(user.id, clean_text)
    try:
        _sync_gemini_settings()
        main_agent = agent_instance or MainAgent()
        lightweight = agent_instance is None and not needs_specialist_routing(clean_text)
        context = _build_user_context(db, user, lightweight=lightweight)

        user_msg = ChatMessage(user_id=user.id, role="user", content=clean_text)
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        plan, orchestrator_result, early_response = await main_agent.plan_and_delegate_async(clean_text, context)
        return _finalize_and_save_chat(
            db, user, user_msg, clean_text, context, main_agent,
            plan, orchestrator_result, early_response, require_confirmation, t0,
        )
    finally:
        _release_inflight_guard(guard_key)


async def stream_chat_message_events(
    db: Session,
    user: User,
    message_text: str,
    require_confirmation: bool = False,
) -> AsyncIterator[str]:
    """Yield SSE JSON payloads with progressive tokens for direct chats or orchestrated actions."""
    t0 = time.perf_counter()
    clean_text = message_text.strip()
    guard_key = _acquire_inflight_guard(user.id, clean_text)

    try:
        _sync_gemini_settings()
        main_agent = MainAgent()
        is_action_query = needs_specialist_routing(clean_text)
        context = _build_user_context(db, user, lightweight=not is_action_query)

        user_msg = ChatMessage(user_id=user.id, role="user", content=clean_text)
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        yield f"data: {json.dumps({'type': 'start', 'user_message': _to_chat_out(user_msg).model_dump(mode='json')})}\n\n"

        if not main_agent.is_ai_configured():
            early = main_agent._unconfigured_response()
            resp = _finalize_and_save_chat(
                db, user, user_msg, clean_text, context, main_agent, None, None, early, require_confirmation, t0
            )
            yield f"data: {json.dumps({'type': 'done', 'response': resp.model_dump(mode='json')})}\n\n"
            return

        # Fast streaming path for general questions/conversations
        if not is_action_query:
            lang = main_agent._preferred_lang(clean_text, context)
            chunks: list[str] = []
            try:
                async for piece in main_agent.stream_direct_reply(clean_text, context):
                    chunks.append(piece)
                    yield f"data: {json.dumps({'type': 'token', 'text': piece})}\n\n"
                full_reply = "".join(chunks).strip() or "I am here to help."
                early = MainAgentResponse(
                    reply=full_reply,
                    response_language=lang,
                    ai_configured=True,
                    agents_used=["main"],
                )
            except Exception as exc:
                logger.warning("Streaming direct chat failed: %s", exc)
                early = MainAgentResponse(
                    reply=f"I encountered a delay reaching the AI service: {exc}",
                    response_language=lang,
                    ai_configured=True,
                    agents_used=["main"],
                    error=str(exc),
                )

            resp = _finalize_and_save_chat(
                db, user, user_msg, clean_text, context, main_agent, None, None, early, require_confirmation, t0
            )
            yield f"data: {json.dumps({'type': 'done', 'response': resp.model_dump(mode='json')})}\n\n"
            return

        # Action / multi-agent path
        plan, orchestrator_result, early_response = await main_agent.plan_and_delegate_async(clean_text, context)
        resp = _finalize_and_save_chat(
            db, user, user_msg, clean_text, context, main_agent,
            plan, orchestrator_result, early_response, require_confirmation, t0,
        )
        yield f"data: {json.dumps({'type': 'done', 'response': resp.model_dump(mode='json')})}\n\n"
    finally:
        _release_inflight_guard(guard_key)


def confirm_chat_actions(
    db: Session,
    user: User,
    payload: ChatConfirmRequest,
) -> ChatResponseOut:
    """Execute user-confirmed (and optionally user-corrected) proposed actions."""
    settings = get_settings()
    tz_name = user.profile.timezone if user.profile and user.profile.timezone else settings.TIMEZONE

    user_msg = ChatMessage(
        user_id=user.id,
        role="user",
        content=f"Confirmed: {payload.original_message}",
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    executed: list[ExecutedActionResult] = []
    agents_used: list[str] = ["main"]
    for item in payload.actions:
        action = AgentAction(
            action_type=item.action_type,  # type: ignore[arg-type]
            agent=item.agent,  # type: ignore[arg-type]
            payload=item.payload,
            summary=item.summary,
        )
        if item.agent not in agents_used:
            agents_used.append(item.agent)
        executed.append(_execute_action(db, user, action, tz_name))

    succeeded = [a for a in executed if a.success]
    failed = [a for a in executed if not a.success]
    if payload.response_language == "te":
        parts = []
        if succeeded:
            parts.append("సేవ్ చేయబడింది: " + "; ".join(a.message for a in succeeded))
        if failed:
            parts.append("సేవ్ చేయలేకపోయాము: " + "; ".join(a.message for a in failed))
        reply = "\n".join(parts) or "చర్య పూర్తి చేయబడింది."
    else:
        parts = []
        if succeeded:
            parts.append("Confirmed & Saved: " + "; ".join(a.message for a in succeeded))
        if failed:
            parts.append("Could not save: " + "; ".join(a.message for a in failed))
        reply = "\n".join(parts) or "Confirmed."

    executed_dicts = [a.model_dump() for a in executed]
    assistant_msg = ChatMessage(
        user_id=user.id,
        role="assistant",
        content=reply,
        agents_used=json.dumps(agents_used),
        actions_json=json.dumps(executed_dicts),
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return ChatResponseOut(
        user_message=_to_chat_out(user_msg),
        assistant_message=_to_chat_out(assistant_msg),
        response_language=payload.response_language,
        ai_configured=settings.is_gemini_configured(),
        agents_used=agents_used,
        executed_actions=[ChatActionOut(**a) for a in executed_dicts],
    )
