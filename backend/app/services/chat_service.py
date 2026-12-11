"""Chat orchestration service connecting backend DB state with SAATHI AI multi-agent system."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from agents.main_agent import MainAgent
from agents.schemas.agent_schemas import AgentAction, ExecutedActionResult
from agents.tools.gemini_client import gemini_client
from backend.app.config import get_settings
from backend.app.models.chat import ChatMessage
from backend.app.models.user import User
from backend.app.schemas.chat import ChatActionOut, ChatMessageOut, ChatResponseOut
from backend.app.schemas.household import (
    HouseholdTaskCreate,
    HouseholdTaskUpdate,
    ShoppingItemCreate,
    ShoppingItemUpdate,
)
from backend.app.schemas.memory import MemoryCreate
from backend.app.schemas.reminder import ReminderCreate
from backend.app.schemas.routine import RoutineCreate
from backend.app.schemas.safety import SafetyCheckinCreate, TrustedContactCreate
from backend.app.schemas.social import SocialReminderCreate
from backend.app.services import (
    household_service,
    memory_service,
    reminder_service,
    routine_service,
    safety_service,
    social_service,
)

logger = logging.getLogger("saathi.chat_service")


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


def _build_user_context(db: Session, user: User) -> dict[str, Any]:
    settings = get_settings()
    tz_name = user.profile.timezone if user.profile and user.profile.timezone else settings.TIMEZONE
    local_now = datetime.now(_get_zone(tz_name))

    reminders = reminder_service.list_reminders(db, user.id)
    routines = routine_service.list_routine_tasks(db, user.id)
    household_tasks = household_service.list_household_tasks(db, user.id)
    shopping_items = household_service.list_shopping_items(db, user.id)
    checkins = safety_service.list_checkins(db, user.id)
    contacts = safety_service.list_trusted_contacts(db, user.id)
    social_reminders = social_service.list_social_reminders(db, user.id)
    consent_enabled = memory_service.is_memory_consent_enabled(user)
    memories = memory_service.list_memories(db, user.id) if consent_enabled else []

    recent_chat = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.desc())
        .limit(10)
        .all()
    )
    recent_chat.reverse()

    return {
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "preferred_language": user.profile.preferred_language if user.profile else "en",
            "timezone": tz_name,
        },
        "timezone": tz_name,
        "current_datetime": local_now.isoformat(timespec="seconds"),
        "current_date": local_now.date().isoformat(),
        "memory_consent": consent_enabled,
        "memories": [
            {
                "id": m.id,
                "category": m.category,
                "key": m.key,
                "value": m.value,
                "user_approved": m.user_approved,
            }
            for m in memories[:30]
        ],
        "reminders": [
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "remind_at": r.remind_at.isoformat(),
                "is_completed": r.is_completed,
                "is_recurring": r.is_recurring,
            }
            for r in reminders[:25]
        ],
        "routine_tasks": [
            {
                "id": t.id,
                "title": t.title,
                "routine_type": t.routine_type,
                "scheduled_time": t.scheduled_time,
                "is_completed": t.is_completed,
            }
            for t in routines[:30]
        ],
        "household_tasks": [
            {
                "id": h.id,
                "title": h.title,
                "category": h.category,
                "due_date": h.due_date.isoformat() if h.due_date else None,
                "is_completed": h.is_completed,
            }
            for h in household_tasks[:25]
        ],
        "shopping_items": [
            {
                "id": s.id,
                "name": s.name,
                "quantity": s.quantity,
                "is_purchased": s.is_purchased,
            }
            for s in shopping_items[:30]
        ],
        "safety_checkins": [
            {
                "id": c.id,
                "label": c.label,
                "status": c.status,
                "scheduled_at": c.scheduled_at.isoformat(),
                "is_test_mode": c.is_test_mode,
            }
            for c in checkins[:15]
        ],
        "trusted_contacts": [
            {
                "id": tc.id,
                "name": tc.name,
                "relationship_label": tc.relationship_label,
                "notify_consent": tc.notify_consent,
            }
            for tc in contacts[:15]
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
            for sr in social_reminders[:20]
        ],
        "summary": {
            "upcoming_reminders": sum(1 for r in reminders if not r.is_completed),
            "pending_routines": sum(1 for t in routines if not t.is_completed),
            "pending_household_tasks": sum(1 for h in household_tasks if not h.is_completed),
            "shopping_items_remaining": sum(1 for s in shopping_items if not s.is_purchased),
            "pending_safety_checkins": sum(1 for c in checkins if c.status in ("pending", "test")),
            "upcoming_social_reminders": sum(1 for sr in social_reminders if not sr.is_completed),
        },
        "chat_history": [{"role": m.role, "content": m.content} for m in recent_chat],
    }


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

        if action.action_type == "save_memory":
            created = memory_service.create_memory(
                db,
                user,
                MemoryCreate(
                    category=str(p.get("category") or "preference"),
                    key=str(p["key"]),
                    value=str(p["value"]),
                    user_approved=True,
                ),
            )
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Saved preference '{created.key}'",
                record_id=created.id,
            )

        if action.action_type == "delete_memory":
            target = None
            if p.get("memory_id"):
                target = memory_service.get_memory(db, user.id, int(p["memory_id"]))
            if target is None and p.get("key_match"):
                needle = str(p["key_match"]).lower()
                for mem in memory_service.list_memories(db, user.id):
                    if needle in mem.key.lower() or needle in mem.value.lower():
                        target = mem
                        break
            if target is None:
                return ExecutedActionResult(
                    action_type=action.action_type,
                    agent=action.agent,
                    success=False,
                    message="Could not find that memory to delete.",
                )
            key = target.key
            mem_id = target.id
            memory_service.delete_memory(db, target)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Deleted memory '{key}'",
                record_id=mem_id,
            )

        if action.action_type == "list_memories":
            rows = memory_service.list_memories(db, user.id)
            return ExecutedActionResult(
                action_type=action.action_type,
                agent=action.agent,
                success=True,
                message=f"Retrieved {len(rows)} saved memory item(s)",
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


def process_chat_message(
    db: Session,
    user: User,
    message_text: str,
    agent_instance: Optional[MainAgent] = None,
) -> ChatResponseOut:
    _sync_gemini_settings()
    main_agent = agent_instance or MainAgent()
    context = _build_user_context(db, user)

    user_msg = ChatMessage(
        user_id=user.id,
        role="user",
        content=message_text.strip(),
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    plan, orchestrator_result, early_response = main_agent.plan_and_delegate(message_text.strip(), context)

    if early_response is not None:
        final_response = early_response
    else:
        assert orchestrator_result is not None
        tz_name = context["timezone"]
        executed = [
            _execute_action(db, user, action, tz_name)
            for action in orchestrator_result.proposed_actions
        ]
        resp_lang = plan.response_language if plan else "en"
        final_response = main_agent.finalize_response(
            message_text.strip(),
            orchestrator_result,
            executed,
            response_language=resp_lang,
        )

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

    return ChatResponseOut(
        user_message=_to_chat_out(user_msg),
        assistant_message=_to_chat_out(assistant_msg),
        response_language=final_response.response_language,
        ai_configured=final_response.ai_configured,
        needs_clarification=final_response.needs_clarification,
        agents_used=list(final_response.agents_used),
        executed_actions=[ChatActionOut(**a) for a in executed_dicts],
        error=final_response.error,
    )
