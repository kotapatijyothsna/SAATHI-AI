"""Universal AI Care Journey service with Gemini orchestration, reminder sync, and progress tracking."""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from agents.agent_orchestrator import AgentOrchestrator
from agents.schemas.agent_schemas import CareJourneyAIPlan, CareJourneyPlannedTask
from agents.tools.gemini_client import GeminiConfigurationError, gemini_client
from backend.app.config import get_settings
from backend.app.models.journey import (
    CareJourney,
    CareJourneyCategory,
    CareJourneyCheckIn,
    CareJourneyProgress,
    CareJourneyReminder,
    CareJourneyTask,
)
from backend.app.models.reminder import Reminder
from backend.app.models.user import User
from backend.app.schemas.care_journey_v1 import (
    CareJourneyCategoryCreate,
    CareJourneyCheckInCreate,
    CareJourneyCreateV1,
    CareJourneyTaskCreate,
    CareJourneyTaskUpdate,
    CareJourneyUpdateV1,
)
from backend.app.schemas.reminder import ReminderCreate
from backend.app.services import EmergencyEscalationService, audit_service, reminder_service
from backend.app.services.notification_service import create_notification

logger = logging.getLogger("saathi.care_journey_v1")

DEFAULT_CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "medical_care",
        "name": "Medical Care",
        "description": "Hospital visits, doctor consultations, medical test schedules, treatment follow-ups, and recovery progress.",
        "icon": "Stethoscope",
        "color": "primary",
        "recommended_agents": ["health_reminder", "routine"],
        "sample_prompts": [
            "I want to recover after my hospital treatment.",
            "Manage my upcoming cardiology consultation, lab tests, and recovery follow-up.",
        ],
        "sort_order": 1,
    },
    {
        "slug": "medication_care",
        "name": "Medication Care",
        "description": "User-entered medicine schedules, reminders, missed medicine tracking, adherence history, and optional trusted contact escalation.",
        "icon": "Pill",
        "color": "teal",
        "recommended_agents": ["health_reminder", "safety"],
        "sample_prompts": [
            "Help me track my morning and evening prescribed medicines and build adherence.",
            "Organize my daily tablet reminders with trusted contact follow-up if missed.",
        ],
        "sort_order": 2,
    },
    {
        "slug": "mental_wellness",
        "name": "Mental Wellness",
        "description": "Daily emotional check-ins, stress management activities, mood tracking, personal wellness goals, and positive habits.",
        "icon": "Brain",
        "color": "primary",
        "recommended_agents": ["wellbeing"],
        "sample_prompts": [
            "I want to improve my mental wellness and reduce daily stress.",
            "Build a calm daily check-in routine with breathing exercises and journaling.",
        ],
        "sort_order": 3,
    },
    {
        "slug": "daily_living",
        "name": "Daily Living Care",
        "description": "Daily routines, water reminders, meal schedules, sleep schedules, exercise reminders, and everyday responsibilities.",
        "icon": "Sun",
        "color": "teal",
        "recommended_agents": ["routine", "household"],
        "sample_prompts": [
            "Help me stay consistent with water intake, regular meals, light walks, and sleep schedule.",
            "Create an easy daily routine for hydration, meals, and household tasks.",
        ],
        "sort_order": 4,
    },
    {
        "slug": "elderly_care",
        "name": "Elderly Care",
        "description": "Daily check-ins, routine monitoring, medication schedules, appointment tracking, caregiver updates, and family support.",
        "icon": "HeartHandshake",
        "color": "primary",
        "recommended_agents": ["health_reminder", "routine", "safety", "social_connection"],
        "sample_prompts": [
            "My father needs assistance managing his daily routine, medicines and hospital appointments.",
            "Coordinate daily check-ins, meals, medicines, and family updates for my mother.",
        ],
        "sort_order": 5,
    },
    {
        "slug": "personal_care",
        "name": "Personal Care",
        "description": "Fitness goals, healthy lifestyle plans, personal development goals, habit tracking, and wellness activities.",
        "icon": "Sparkles",
        "color": "teal",
        "recommended_agents": ["routine", "wellbeing"],
        "sample_prompts": [
            "Build a 30-day healthy lifestyle plan with stretching, brisk walking, and reading.",
            "Track my personal fitness habits, hydration, and self-care goals.",
        ],
        "sort_order": 6,
    },
    {
        "slug": "caregiver_support",
        "name": "Caregiver Support",
        "description": "Caregiver assignments, care schedules, family coordination, care progress updates, and important task tracking.",
        "icon": "Users",
        "color": "primary",
        "recommended_agents": ["social_connection", "routine"],
        "sample_prompts": [
            "Coordinate family caregiver shifts, grocery pickups, and weekly care progress updates.",
            "Organize shared caregiving tasks and caregiver rest reminders.",
        ],
        "sort_order": 7,
    },
]

DEMO_TEMPLATES: dict[str, dict[str, Any]] = {
    "medical_care": {
        "overview": "Structured non-clinical medical coordination plan covering follow-ups, test prep, user-approved reminders, and daily recovery check-ins.",
        "goals": [
            "Stay prepared for doctor consultations and follow-up visits",
            "Track prescribed recovery activities and daily wellbeing",
        ],
        "daily_schedule": [
            "08:30 — Morning recovery & comfort check-in",
            "10:00 — Follow-up appointment / test preparation",
            "18:00 — Evening progress note & next-day prep",
        ],
        "weekly_focus": "Keep all medical questions, reports, and follow-up dates organized ahead of consultations.",
        "tasks": [
            ("Follow-up appointment tracking", "Confirm date, time, and questions for your next doctor visit.", "appointment", "high", "once", "09:30", True, 1),
            ("User-approved medication reminder", "Follow only your healthcare professional's written prescription schedule.", "medication", "high", "daily", "08:30", True, 0),
            ("Recovery activity tracking", "Log light rest, hydration, or doctor-approved mobility steps.", "routine", "medium", "daily", "16:00", True, 0),
            ("Daily check-in & progress summary", "Record how you are feeling today to share at your follow-up.", "checkin", "medium", "daily", "19:30", True, 0),
        ],
        "recommendations": [
            "Bring a written list of symptoms and current medications to every visit.",
            "Contact a qualified clinician before making any changes to treatment or medicine dosages.",
        ],
    },
    "medication_care": {
        "overview": "Consistent adherence support for user-entered medicine schedules with optional trusted-contact missed-dose notice.",
        "goals": [
            "Follow user-entered medication timing consistently",
            "Maintain an accurate adherence log for doctor visits",
        ],
        "daily_schedule": [
            "08:00 — Morning medication reminder (per your prescription)",
            "13:00 — Afternoon check & water intake",
            "20:00 — Evening medication reminder & adherence log",
        ],
        "weekly_focus": "Review missed doses and keep prescription refills prepared ahead of time.",
        "tasks": [
            ("Morning medicine reminder", "Take your user-entered morning schedule as prescribed by your doctor.", "medication", "high", "daily", "08:00", True, 0),
            ("Midday hydration check", "Drink a glass of water and verify afternoon medicine organizer.", "hydration", "medium", "daily", "13:00", True, 0),
            ("Evening medicine reminder", "Complete your user-entered evening schedule and mark adherence.", "medication", "high", "daily", "20:00", True, 0),
            ("Weekly pillbox & refill check", "Check remaining tablet count and plan refills 5 days early.", "medication", "medium", "weekly", "10:00", True, 3),
        ],
        "recommendations": [
            "SAATHI AI never prescribes medicines or alters dosages; verify any changes with your doctor.",
            "Enable trusted contact escalation in preferences if you want family notified on missed doses.",
        ],
    },
    "mental_wellness": {
        "overview": "Gentle daily emotional care plan combining mood check-ins, breathing exercises, relaxation, and reflective journaling.",
        "goals": [
            "Reduce daily stress through short breathing and mindfulness breaks",
            "Track mood patterns and celebrate positive daily moments",
        ],
        "daily_schedule": [
            "08:30 — Morning intention & 5-minute breathing exercise",
            "14:00 — Midday stress reset walk or music break",
            "21:00 — Evening mood check-in & gratitude journaling",
        ],
        "weekly_focus": "Notice what calms your mind and schedule one enjoyable social or outdoor activity.",
        "tasks": [
            ("Daily mood check-in", "Rate your mood and energy level and note what is on your mind.", "checkin", "high", "daily", "09:00", True, 0),
            ("5-minute box breathing exercise", "Slow breathing: inhale 4s, hold 4s, exhale 4s, hold 4s.", "wellness", "medium", "daily", "13:30", True, 0),
            ("Afternoon relaxation break", "Step away from screens for tea, gentle stretching, or calm music.", "wellness", "medium", "daily", "16:30", True, 0),
            ("Evening gratitude journaling", "Write 2–3 calm reflections or things you appreciated today.", "habit", "low", "daily", "21:00", True, 0),
        ],
        "recommendations": [
            "Keep goals small and compassionate; even 5 minutes of quiet breathing helps.",
            "Reach out to a trusted loved one or qualified counselor whenever stress feels overwhelming.",
        ],
    },
    "daily_living": {
        "overview": "Balanced everyday routine covering hydration, nutritious meals, movement, and restful sleep.",
        "goals": [
            "Build reliable anchors for meals, hydration, and sleep",
            "Stay active and organized without feeling rushed",
        ],
        "daily_schedule": [
            "07:30 — Morning hydration & light stretch",
            "08:30 / 13:00 / 19:30 — Regular balanced meals",
            "22:00 — Wind-down & sleep schedule",
        ],
        "weekly_focus": "Keep wake-up, meal, and sleep times steady within a 30-minute window.",
        "tasks": [
            ("Morning water & stretch", "Start the day with a glass of water and 5 minutes of gentle movement.", "hydration", "medium", "daily", "07:30", True, 0),
            ("Balanced meal schedule check", "Enjoy breakfast, lunch, and dinner on time without skipping meals.", "meal", "high", "daily", "13:00", True, 0),
            ("Afternoon exercise / walk reminder", "Take a 15–20 minute walk or light mobility session.", "exercise", "medium", "daily", "17:30", True, 0),
            ("Evening wind-down & sleep prep", "Dim lights, prepare next-day essentials, and rest on schedule.", "routine", "medium", "daily", "21:30", True, 0),
        ],
        "recommendations": [
            "Pair water reminders with existing habits like meals.",
            "Adjust walk intensity based on daily energy check-ins.",
        ],
    },
    "elderly_care": {
        "overview": "Coordinated elderly care routine integrating morning/evening medicines, meals, health check-ins, appointments, and family updates.",
        "goals": [
            "Support safe daily independence with clear reminders",
            "Keep family caregivers informed and appointments on schedule",
        ],
        "daily_schedule": [
            "08:00 — Morning medicine & breakfast reminder",
            "11:00 — Daily health check-in",
            "16:30 — Afternoon gentle activity & hydration",
            "20:00 — Evening medicine & family update",
        ],
        "weekly_focus": "Confirm upcoming doctor visits 48 hours ahead and share a weekly progress summary with family.",
        "tasks": [
            ("Morning medicine reminder", "Follow user-entered morning medication schedule with water.", "medication", "high", "daily", "08:00", True, 0),
            ("Breakfast & hydration reminder", "Nutritious breakfast and morning fluids.", "meal", "high", "daily", "08:45", True, 0),
            ("Daily health check-in", "Check comfort, energy, and mood for the day.", "checkin", "high", "daily", "11:00", True, 0),
            ("Afternoon activity reminder", "Light walk, stretching, or relaxing social call.", "exercise", "medium", "daily", "16:30", True, 0),
            ("Evening medicine reminder", "Complete user-entered evening medication schedule.", "medication", "high", "daily", "20:00", True, 0),
            ("Upcoming appointment & family update", "Review next clinic visit and share progress with family caregivers.", "caregiver", "medium", "weekly", "18:00", True, 2),
        ],
        "recommendations": [
            "Keep emergency card details and preferred hospital up to date in Settings.",
            "Use Family Circle permissions so caregivers see only approved updates.",
        ],
    },
    "personal_care": {
        "overview": "Motivating personal lifestyle plan to build fitness, mindfulness, and steady personal development habits.",
        "goals": [
            "Stay active and energized through sustainable daily habits",
            "Track personal growth milestones week by week",
        ],
        "daily_schedule": [
            "07:00 — Morning workout or brisk walk",
            "12:30 — Hydration & healthy lunch check",
            "20:30 — Personal learning / reading & habit review",
        ],
        "weekly_focus": "Focus on consistency over intensity—celebrate 5+ completed days each week.",
        "tasks": [
            ("Morning fitness session", "20–30 minutes of walking, yoga, or strength routine.", "exercise", "high", "daily", "07:00", True, 0),
            ("Daily hydration goal", "Drink water steadily throughout morning and afternoon.", "hydration", "medium", "daily", "11:00", True, 0),
            ("Personal growth / skill time", "Dedicate 20 minutes to reading, learning, or a hobby.", "habit", "medium", "daily", "19:00", True, 0),
            ("Weekly habit reflection", "Review completed habits and set next week's target.", "wellness", "low", "weekly", "18:00", True, 6),
        ],
        "recommendations": [
            "Start with realistic targets so daily completion feels rewarding.",
        ],
    },
    "caregiver_support": {
        "overview": "Structured family & caregiver coordination plan to balance shifts, important errands, and caregiver self-care.",
        "goals": [
            "Share responsibilities clearly across family members",
            "Prevent caregiver burnout with planned updates and respite breaks",
        ],
        "daily_schedule": [
            "09:00 — Morning shift & priority check",
            "15:00 — Errand / supply & appointment coordination",
            "20:00 — End-of-day family handoff note",
        ],
        "weekly_focus": "Review upcoming appointments and rotate caregiver coverage fairly.",
        "tasks": [
            ("Assign daily caregiver lead", "Confirm who is covering morning and evening care check-ins.", "caregiver", "high", "daily", "09:00", True, 0),
            ("Essential supplies & medication stock check", "Verify groceries, prescriptions, and household essentials.", "routine", "medium", "weekly", "11:00", True, 1),
            ("Family care progress update", "Share a brief daily summary note in Family Circle.", "caregiver", "medium", "daily", "20:00", True, 0),
            ("Caregiver rest & recharge break", "Schedule 30 minutes of personal rest for the primary caregiver.", "wellness", "medium", "daily", "16:00", True, 0),
        ],
        "recommendations": [
            "Share task status openly so no single caregiver carries everything alone.",
        ],
    },
}


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _tz_for(user: User) -> ZoneInfo:
    name = user.profile.timezone if user.profile and user.profile.timezone else "Asia/Kolkata"
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("Asia/Kolkata")


def _safe_json_loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def ensure_default_categories(db: Session) -> list[CareJourneyCategory]:
    existing = {c.slug: c for c in db.query(CareJourneyCategory).all()}
    created_any = False
    for spec in DEFAULT_CATEGORIES:
        if spec["slug"] not in existing:
            cat = CareJourneyCategory(
                slug=spec["slug"],
                name=spec["name"],
                description=spec["description"],
                icon=spec["icon"],
                color=spec["color"],
                recommended_agents=json.dumps(spec["recommended_agents"]),
                sample_prompts=json.dumps(spec["sample_prompts"]),
                is_active=True,
                sort_order=spec["sort_order"],
            )
            db.add(cat)
            created_any = True
    if created_any:
        db.commit()
    return (
        db.query(CareJourneyCategory)
        .filter(CareJourneyCategory.is_active.is_(True))
        .order_by(CareJourneyCategory.sort_order.asc(), CareJourneyCategory.id.asc())
        .all()
    )


def serialize_category(cat: CareJourneyCategory) -> dict[str, Any]:
    return {
        "id": cat.id,
        "slug": cat.slug,
        "name": cat.name,
        "description": cat.description,
        "icon": cat.icon,
        "color": cat.color,
        "recommended_agents": _safe_json_loads(cat.recommended_agents, []),
        "sample_prompts": _safe_json_loads(cat.sample_prompts, []),
        "is_active": cat.is_active,
        "sort_order": cat.sort_order,
    }


def create_category(db: Session, data: CareJourneyCategoryCreate) -> CareJourneyCategory:
    ensure_default_categories(db)
    if db.query(CareJourneyCategory).filter(CareJourneyCategory.slug == data.slug).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Category '{data.slug}' already exists.")
    max_order = db.query(CareJourneyCategory).count()
    cat = CareJourneyCategory(
        slug=data.slug.strip(),
        name=data.name.strip(),
        description=data.description.strip(),
        icon=data.icon.strip(),
        color=data.color.strip(),
        recommended_agents=json.dumps(data.recommended_agents),
        sample_prompts=json.dumps(data.sample_prompts),
        is_active=True,
        sort_order=max_order + 1,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


def _resolve_category(db: Session, slug: str) -> CareJourneyCategory:
    ensure_default_categories(db)
    cat = db.query(CareJourneyCategory).filter(CareJourneyCategory.slug == slug, CareJourneyCategory.is_active.is_(True)).first()
    if not cat:
        raise HTTPException(status_code=422, detail=f"Unknown care journey category '{slug}'.")
    return cat


def _reminder_category_for(task_category: str) -> str:
    if task_category == "medication":
        return "medication"
    if task_category == "appointment":
        return "appointment"
    if task_category == "hydration":
        return "water"
    return "general"


def _compute_remind_at(
    tz: ZoneInfo,
    start_date: Optional[date],
    day_offset: int,
    hhmm: Optional[str],
    due_at: Optional[datetime] = None,
) -> datetime:
    if due_at is not None:
        return _utc(due_at)
    base_date = (start_date or datetime.now(tz).date()) + timedelta(days=max(0, day_offset))
    hour, minute = 9, 0
    if hhmm and ":" in hhmm:
        try:
            parts = hhmm.split(":")
            hour = max(0, min(23, int(parts[0])))
            minute = max(0, min(59, int(parts[1])))
        except ValueError:
            hour, minute = 9, 0
    local_dt = datetime.combine(base_date, time(hour, minute), tzinfo=tz)
    now_local = datetime.now(tz)
    if local_dt <= now_local:
        local_dt = now_local + timedelta(minutes=15)
    return local_dt.astimezone(timezone.utc)


def _create_linked_reminder(
    db: Session,
    user: User,
    journey: CareJourney,
    task: CareJourneyTask,
    escalate_on_miss: bool = False,
) -> CareJourneyReminder:
    tz = _tz_for(user)
    remind_at = _compute_remind_at(tz, journey.start_date, 0, task.reminder_time, task.due_at)
    is_rec = task.frequency in ("daily", "weekly")
    rec_pattern = task.frequency if is_rec else None
    rem_cat = _reminder_category_for(task.task_category)

    rem = reminder_service.create_reminder(
        db,
        user.id,
        ReminderCreate(
            title=f"[{journey.title[:60]}] {task.title}"[:200],
            description=task.description or f"Care journey task from {journey.title}",
            category=rem_cat,
            remind_at=remind_at,
            is_recurring=is_rec,
            recurrence_pattern=rec_pattern,
        ),
    )

    cjr = CareJourneyReminder(
        journey_id=journey.id,
        task_id=task.id,
        user_id=user.id,
        reminder_id=rem.id,
        title=task.title[:200],
        remind_at=remind_at,
        reminder_type=task.task_category,
        is_recurring=is_rec,
        recurrence_pattern=rec_pattern,
        escalate_on_miss=bool(escalate_on_miss and task.task_category == "medication"),
        status="scheduled",
    )
    db.add(cjr)
    db.commit()
    db.refresh(cjr)
    return cjr


def _recalculate_progress(
    db: Session,
    journey: CareJourney,
    milestone_note: Optional[str] = None,
    ai_recommendation: Optional[str] = None,
) -> CareJourneyProgress:
    tasks = db.query(CareJourneyTask).filter(CareJourneyTask.journey_id == journey.id).all()
    total = len(tasks)
    completed = sum(1 for t in tasks if t.is_completed or t.status == "completed")
    skipped = sum(1 for t in tasks if t.status == "skipped")
    missed = sum(1 for t in tasks if t.status == "missed")
    pending = sum(1 for t in tasks if t.status in ("pending", "in_progress") and not t.is_completed)

    denom = max(1, total)
    pct = round(((completed + skipped) / denom) * 100.0, 1) if total > 0 else 0.0
    journey.progress_percentage = pct
    if total > 0 and completed + skipped == total and journey.status == "active":
        journey.status = "completed"

    snap = CareJourneyProgress(
        journey_id=journey.id,
        user_id=journey.user_id,
        total_tasks=total,
        completed_tasks=completed,
        pending_tasks=pending,
        missed_tasks=missed,
        progress_percentage=pct,
        milestone_note=milestone_note,
        ai_recommendation=ai_recommendation,
    )
    db.add(snap)
    db.commit()
    db.refresh(journey)
    db.refresh(snap)
    return snap


def _build_demo_plan(category_slug: str, title: str, description: str) -> CareJourneyAIPlan:
    tpl = DEMO_TEMPLATES.get(category_slug, DEMO_TEMPLATES["daily_living"])
    tasks = [
        CareJourneyPlannedTask(
            title=t_title,
            description=t_desc,
            task_category=t_cat,
            priority=t_prio,
            frequency=t_freq,
            reminder_time=t_time,
            reminder_enabled=t_rem,
            day_offset=t_off,
        )
        for (t_title, t_desc, t_cat, t_prio, t_freq, t_time, t_rem, t_off) in tpl["tasks"]
    ]
    return CareJourneyAIPlan(
        plan_title=f"{title} — Structured Starter Plan",
        overview=f"{tpl['overview']} Tailored for: {description[:220]}",
        goals=list(tpl["goals"]),
        daily_schedule=list(tpl["daily_schedule"]),
        tasks=tasks,
        recommendations=list(tpl["recommendations"]),
        weekly_focus=tpl["weekly_focus"],
    )


def create_care_journey(db: Session, user: User, data: CareJourneyCreateV1) -> CareJourney:
    if data.start_date and data.end_date and data.end_date < data.start_date:
        raise HTTPException(status_code=422, detail="end_date cannot be before start_date.")

    if data.idempotency_key:
        existing = (
            db.query(CareJourney)
            .filter(CareJourney.user_id == user.id, CareJourney.idempotency_key == data.idempotency_key)
            .first()
        )
        if existing:
            return existing

    cat = _resolve_category(db, data.category)
    tz = _tz_for(user)
    start_d = data.start_date or datetime.now(tz).date()

    journey = CareJourney(
        user_id=user.id,
        category_id=cat.id,
        category=cat.slug,
        title=data.title.strip(),
        description=data.description.strip(),
        journey_type="universal",
        request_text=data.description.strip(),
        status="active",
        start_date=start_d,
        end_date=data.end_date,
        progress_percentage=0.0,
        reminder_preferences_json=data.reminder_preferences.model_dump_json(),
        agents_used_json=cat.recommended_agents,
        extraction_source="user",
        idempotency_key=data.idempotency_key,
        created_by_user_id=user.id,
    )
    db.add(journey)
    db.commit()
    db.refresh(journey)

    audit_service.record_audit(
        db=db,
        owner_user_id=user.id,
        actor_user_id=user.id,
        actor_name=user.full_name,
        actor_role="user",
        action="created",
        object_type="care_journey",
        object_id=journey.id,
        reason=f"Created {cat.name} care journey '{journey.title}'",
    )

    if data.auto_generate_plan:
        generate_ai_care_plan(db, user, journey, regenerate=False, allow_demo_fallback=True)
        db.refresh(journey)
    return journey


def generate_ai_care_plan(
    db: Session,
    user: User,
    journey: CareJourney,
    regenerate: bool = False,
    allow_demo_fallback: bool = True,
) -> tuple[CareJourney, bool, str, list[str], Optional[str]]:
    """Generate and persist a structured care plan using Gemini + AgentOrchestrator."""
    if journey.ai_plan_json and journey.tasks and not regenerate:
        existing_agents = _safe_json_loads(journey.agents_used_json, [])
        is_ai = journey.extraction_source == "gemini"
        return (
            journey,
            is_ai,
            "gemini" if is_ai else "demo_template",
            existing_agents,
            None,
        )

    cat = _resolve_category(db, journey.category)
    rem_prefs = _safe_json_loads(journey.reminder_preferences_json, {"enabled": True, "preferred_time": "09:00"})
    settings = get_settings()
    gemini_client.refresh_config(api_key=settings.GEMINI_API_KEY, model_name=settings.GEMINI_MODEL)

    tz = _tz_for(user)
    orchestrator = AgentOrchestrator(gemini_client)
    ai_generated = False
    generation_source = "demo_template"
    notice: Optional[str] = None
    agents_used: list[str] = []

    if gemini_client.is_configured():
        try:
            plan, raw_agents = orchestrator.plan_care_journey(
                category_slug=cat.slug,
                category_name=cat.name,
                title=journey.title,
                description=journey.description or journey.request_text,
                start_date=journey.start_date.isoformat() if journey.start_date else None,
                end_date=journey.end_date.isoformat() if journey.end_date else None,
                reminder_prefs=rem_prefs,
                context={"timezone": tz.key},
            )
            ai_generated = True
            generation_source = "gemini"
            agents_used = list(raw_agents)
        except (GeminiConfigurationError, TimeoutError) as exc:
            logger.warning("Gemini Care Journey generation error for journey=%s: %s", journey.id, exc)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=f"Gemini AI could not generate the care plan in time: {exc}",
            ) from exc
        except Exception as exc:
            logger.exception("Gemini Care Journey generation failed for journey=%s: %s", journey.id, exc)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Failed to generate AI care plan from Gemini: {exc}",
            ) from exc
    else:
        if not allow_demo_fallback:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Gemini AI is not configured. Set GEMINI_API_KEY in backend/.env to generate AI plans.",
            )
        plan = _build_demo_plan(cat.slug, journey.title, journey.description or journey.request_text)
        agents_used = [str(a) for a in orchestrator.select_agents_for_care_journey(cat.slug, journey.description or "")]
        notice = "Gemini API key is not configured; generated a structured starter plan in Demo Mode."

    # Clear existing pending tasks only when explicitly regenerating
    if regenerate:
        for old_rem in list(journey.journey_reminders):
            if old_rem.reminder_id:
                r = reminder_service.get_reminder(db, user.id, old_rem.reminder_id)
                if r:
                    reminder_service.delete_reminder(db, r)
            db.delete(old_rem)
        for old_task in list(journey.tasks):
            if not old_task.is_completed:
                db.delete(old_task)
        db.commit()

    existing_titles = {t.title.strip().lower() for t in journey.tasks}
    reminders_enabled_globally = bool(rem_prefs.get("enabled", True))
    escalate_meds = bool(rem_prefs.get("escalate_missed_medication", False))

    for idx, p_task in enumerate(plan.tasks):
        clean_title = p_task.title.strip()[:200]
        if clean_title.lower() in existing_titles:
            continue
        existing_titles.add(clean_title.lower())
        due_dt = _compute_remind_at(tz, journey.start_date, p_task.day_offset, p_task.reminder_time)
        rem_on = bool(reminders_enabled_globally and p_task.reminder_enabled)

        task = CareJourneyTask(
            journey_id=journey.id,
            user_id=user.id,
            title=clean_title,
            description=p_task.description.strip() if p_task.description else None,
            task_category=p_task.task_category,
            due_at=due_dt,
            status="pending",
            is_completed=False,
            priority=p_task.priority,
            frequency=p_task.frequency,
            reminder_enabled=rem_on,
            reminder_time=p_task.reminder_time or rem_prefs.get("preferred_time", "09:00"),
            reminder_settings_json=json.dumps({"escalate_on_miss": escalate_meds and p_task.task_category == "medication"}),
            order_index=idx,
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        if rem_on:
            _create_linked_reminder(
                db,
                user,
                journey,
                task,
                escalate_on_miss=escalate_meds and p_task.task_category == "medication",
            )

    journey.ai_plan_json = json.dumps(plan.model_dump(), default=str)
    journey.agents_used_json = json.dumps(agents_used)
    journey.extraction_source = "gemini" if ai_generated else "rules"
    journey.ai_summary = plan.overview
    db.commit()

    _recalculate_progress(
        db,
        journey,
        milestone_note=f"Care plan generated ({generation_source})",
        ai_recommendation=plan.recommendations[0] if plan.recommendations else None,
    )
    db.refresh(journey)
    return journey, ai_generated, generation_source, agents_used, notice


def list_care_journeys(
    db: Session,
    user_id: int,
    category: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> list[CareJourney]:
    query = db.query(CareJourney).filter(
        CareJourney.user_id == user_id,
        CareJourney.journey_type == "universal",
    )
    if category and category != "all":
        query = query.filter(CareJourney.category == category)
    if status_filter and status_filter != "all":
        query = query.filter(CareJourney.status == status_filter)
    return query.order_by(CareJourney.created_at.desc(), CareJourney.id.desc()).all()


def get_care_journey(db: Session, user_id: int, journey_id: int) -> CareJourney:
    journey = (
        db.query(CareJourney)
        .filter(CareJourney.id == journey_id, CareJourney.user_id == user_id)
        .first()
    )
    if not journey:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care journey not found.")
    return journey


def update_care_journey(db: Session, user: User, journey: CareJourney, data: CareJourneyUpdateV1) -> CareJourney:
    updates = data.model_dump(exclude_unset=True)
    new_start = updates.get("start_date", journey.start_date)
    new_end = updates.get("end_date", journey.end_date)
    if new_start and new_end and new_end < new_start:
        raise HTTPException(status_code=422, detail="end_date cannot be before start_date.")

    if "category" in updates and updates["category"]:
        cat = _resolve_category(db, updates["category"])
        journey.category_id = cat.id
        journey.category = cat.slug
        updates.pop("category")

    if "reminder_preferences" in updates and updates["reminder_preferences"] is not None:
        journey.reminder_preferences_json = json.dumps(updates.pop("reminder_preferences"))

    for key, val in updates.items():
        if isinstance(val, str):
            val = val.strip()
        setattr(journey, key, val)

    db.commit()
    db.refresh(journey)
    return journey


def delete_care_journey(db: Session, user: User, journey: CareJourney) -> None:
    for cjr in journey.journey_reminders:
        if cjr.reminder_id:
            rem = reminder_service.get_reminder(db, user.id, cjr.reminder_id)
            if rem:
                reminder_service.delete_reminder(db, rem)
    if journey.reminder_id:
        rem = reminder_service.get_reminder(db, user.id, journey.reminder_id)
        if rem:
            reminder_service.delete_reminder(db, rem)
    db.delete(journey)
    db.commit()


def add_task(db: Session, user: User, journey: CareJourney, data: CareJourneyTaskCreate) -> CareJourneyTask:
    next_idx = len(journey.tasks)
    task = CareJourneyTask(
        journey_id=journey.id,
        user_id=user.id,
        title=data.title.strip(),
        description=data.description.strip() if data.description else None,
        task_category=data.task_category.strip() or "general",
        due_at=_utc(data.due_at),
        status="pending",
        is_completed=False,
        priority=data.priority,
        frequency=data.frequency,
        reminder_enabled=data.reminder_enabled,
        reminder_time=data.reminder_time,
        reminder_settings_json=json.dumps({"escalate_on_miss": data.escalate_on_miss}),
        order_index=next_idx,
        notes=data.notes.strip() if data.notes else None,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    if data.reminder_enabled:
        _create_linked_reminder(db, user, journey, task, escalate_on_miss=data.escalate_on_miss)

    _recalculate_progress(db, journey, milestone_note=f"Added task '{task.title}'")
    db.refresh(task)
    return task


def _handle_missed_medication_escalation(
    db: Session,
    user: User,
    journey: CareJourney,
    task: CareJourneyTask,
) -> None:
    """Escalate missed medication reminder ONLY when configured and user consented."""
    prefs = _safe_json_loads(journey.reminder_preferences_json, {})
    task_settings = _safe_json_loads(task.reminder_settings_json, {})
    escalate_configured = bool(
        prefs.get("escalate_missed_medication")
        or task_settings.get("escalate_on_miss")
        or (user.profile and user.profile.emergency_escalation_enabled)
    )
    if not escalate_configured:
        return

    for cjr in task.linked_reminders:
        if cjr.escalated_at is not None:
            return

    EmergencyEscalationService.dispatch_to_consented_contacts(
        db=db,
        user_id=user.id,
        title=f"Missed Medication Notice: {task.title}",
        message=(
            f"{user.full_name} marked or missed a scheduled medication task ('{task.title}') "
            f"in Care Journey '{journey.title}'. Please check in gently when convenient. "
            "(Routine care adherence notice — not an emergency SOS trigger.)"
        ),
        is_test_mode=False,
    )
    now = datetime.now(timezone.utc)
    for cjr in task.linked_reminders:
        cjr.status = "missed"
        cjr.escalated_at = now
    db.commit()


def update_task(
    db: Session,
    user: User,
    journey: CareJourney,
    task_id: int,
    data: CareJourneyTaskUpdate,
) -> CareJourneyTask:
    task = (
        db.query(CareJourneyTask)
        .filter(CareJourneyTask.id == task_id, CareJourneyTask.journey_id == journey.id, CareJourneyTask.user_id == user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care journey task not found.")

    updates = data.model_dump(exclude_unset=True)
    if "is_completed" in updates and "status" not in updates:
        updates["status"] = "completed" if updates["is_completed"] else "pending"
    elif "status" in updates and "is_completed" not in updates:
        updates["is_completed"] = updates["status"] == "completed"

    if "due_at" in updates and updates["due_at"] is not None:
        updates["due_at"] = _utc(updates["due_at"])

    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(task, k, v)

    if task.is_completed:
        task.completed_at = datetime.now(timezone.utc)
        task.status = "completed"
        for cjr in task.linked_reminders:
            cjr.status = "completed"
            if cjr.reminder_id:
                rem = db.query(Reminder).filter(Reminder.id == cjr.reminder_id).first()
                if rem and not rem.is_completed:
                    reminder_service.toggle_complete_reminder(db, rem, completed=True)
    elif task.status == "pending":
        task.completed_at = None

    db.commit()
    db.refresh(task)

    if task.status == "missed":
        if task.task_category == "medication":
            _handle_missed_medication_escalation(db, user, journey, task)
        else:
            for cjr in task.linked_reminders:
                cjr.status = "missed"
            db.commit()
            create_notification(
                db=db,
                user_id=user.id,
                title=f"Missed Care Task: {task.title}",
                message=f"You missed '{task.title}' in {journey.title}. You can reschedule or try again tomorrow.",
                notification_type="reminder",
            )

    _recalculate_progress(db, journey, milestone_note=f"Task '{task.title}' -> {task.status}")
    db.refresh(task)
    return task


def delete_task(db: Session, user: User, journey: CareJourney, task_id: int) -> None:
    task = (
        db.query(CareJourneyTask)
        .filter(CareJourneyTask.id == task_id, CareJourneyTask.journey_id == journey.id, CareJourneyTask.user_id == user.id)
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Care journey task not found.")
    for cjr in task.linked_reminders:
        if cjr.reminder_id:
            rem = reminder_service.get_reminder(db, user.id, cjr.reminder_id)
            if rem:
                reminder_service.delete_reminder(db, rem)
    db.delete(task)
    db.commit()
    _recalculate_progress(db, journey, milestone_note="Removed a task")


def save_check_in(
    db: Session,
    user: User,
    journey: CareJourney,
    data: CareJourneyCheckInCreate,
) -> CareJourneyCheckIn:
    settings = get_settings()
    gemini_client.refresh_config(api_key=settings.GEMINI_API_KEY, model_name=settings.GEMINI_MODEL)

    ai_response: Optional[str] = None
    snapshot = {
        "title": journey.title,
        "category": journey.category,
        "progress_percentage": journey.progress_percentage,
        "pending_tasks": [t.title for t in journey.tasks if not t.is_completed][:8],
    }
    checkin_dict = {
        "mood_score": data.mood_score,
        "energy_level": data.energy_level,
        "status_label": data.status_label,
        "notes": data.notes,
        "feedback": data.feedback,
    }

    if gemini_client.is_configured() and (data.feedback or data.notes or data.status_label in ("stressed", "needs_help")):
        try:
            adj = AgentOrchestrator(gemini_client).adapt_care_journey_from_feedback(snapshot, checkin_dict)
            ai_response = f"{adj.recommendation} {adj.encouragement}".strip()
            if data.apply_ai_adjustments and adj.suggested_tasks:
                for idx, st in enumerate(adj.suggested_tasks[:2]):
                    if not any(t.title.lower() == st.title.strip().lower() for t in journey.tasks):
                        db.add(
                            CareJourneyTask(
                                journey_id=journey.id,
                                user_id=user.id,
                                title=st.title.strip()[:200],
                                description=st.description,
                                task_category=st.task_category,
                                status="pending",
                                priority=st.priority,
                                frequency=st.frequency,
                                reminder_enabled=False,
                                reminder_time=st.reminder_time,
                                order_index=len(journey.tasks) + idx,
                            )
                        )
        except Exception as exc:
            logger.warning("Adaptive check-in AI step failed cleanly: %s", exc)
            ai_response = (
                "Check-in recorded. Consider taking smaller, gentle steps today and prioritizing your high-priority tasks."
            )
    else:
        if data.status_label in ("stressed", "needs_help"):
            ai_response = "Thank you for sharing honestly. Focus on one small restful step today and lean on your support circle if needed."
        else:
            ai_response = "Check-in saved! Keep going at a comfortable, steady pace."

    checkin = CareJourneyCheckIn(
        journey_id=journey.id,
        user_id=user.id,
        mood_score=data.mood_score,
        energy_level=data.energy_level,
        status_label=data.status_label,
        notes=data.notes.strip() if data.notes else None,
        feedback=data.feedback.strip() if data.feedback else None,
        ai_response=ai_response,
    )
    db.add(checkin)
    db.commit()
    db.refresh(checkin)
    _recalculate_progress(db, journey, milestone_note=f"Check-in ({data.status_label})", ai_recommendation=ai_response)
    return checkin


def get_or_generate_summary(
    db: Session,
    user: User,
    journey: CareJourney,
    refresh: bool = False,
) -> dict[str, Any]:
    tasks = journey.tasks
    completed = [t.title for t in tasks if t.is_completed or t.status == "completed"]
    pending = [t.title for t in tasks if t.status in ("pending", "in_progress") and not t.is_completed]
    missed = [t.title for t in tasks if t.status == "missed"]
    checkins = journey.check_ins[:5]

    settings = get_settings()
    gemini_client.refresh_config(api_key=settings.GEMINI_API_KEY, model_name=settings.GEMINI_MODEL)

    if gemini_client.is_configured() and (refresh or not journey.ai_summary):
        try:
            out = AgentOrchestrator(gemini_client).summarize_care_journey(
                {
                    "title": journey.title,
                    "category": journey.category,
                    "status": journey.status,
                    "progress_percentage": journey.progress_percentage,
                    "completed_tasks": completed,
                    "pending_tasks": pending,
                    "missed_tasks": missed,
                    "recent_checkins": [
                        {"status": c.status_label, "mood": c.mood_score, "notes": c.notes, "feedback": c.feedback}
                        for c in checkins
                    ],
                }
            )
            journey.ai_summary = out.summary
            db.commit()
            return {
                "journey_id": journey.id,
                "summary": out.summary,
                "highlights": out.highlights,
                "recommendations": out.recommendations,
                "next_steps": out.next_steps,
                "ai_generated": True,
                "generation_source": "gemini",
            }
        except Exception as exc:
            logger.warning("Gemini summary fallback for journey %s: %s", journey.id, exc)
            if refresh:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Could not generate AI summary from Gemini: {exc}",
                ) from exc

    summary_text = (
        f"'{journey.title}' is currently {journey.status} at {journey.progress_percentage}% completion "
        f"({len(completed)} completed, {len(pending)} pending, {len(missed)} missed)."
    )
    return {
        "journey_id": journey.id,
        "summary": summary_text,
        "highlights": [f"Completed: {', '.join(completed[:4])}"] if completed else ["Journey started — ready for your first task."],
        "recommendations": [
            "Complete high-priority pending tasks first and log a quick daily check-in."
            if pending
            else "All planned tasks are finished!"
        ],
        "next_steps": pending[:3],
        "ai_generated": False,
        "generation_source": "deterministic_summary",
    }


def get_dashboard_stats(db: Session, user_id: int) -> dict[str, Any]:
    journeys = (
        db.query(CareJourney)
        .filter(CareJourney.user_id == user_id, CareJourney.journey_type == "universal")
        .all()
    )
    tasks = db.query(CareJourneyTask).filter(CareJourneyTask.user_id == user_id).all()
    by_cat: dict[str, int] = {}
    for j in journeys:
        by_cat[j.category] = by_cat.get(j.category, 0) + 1

    completed_tasks = sum(1 for t in tasks if t.is_completed or t.status == "completed")
    pending_tasks = sum(1 for t in tasks if not t.is_completed and t.status in ("pending", "in_progress"))
    avg_progress = (
        round(sum(j.progress_percentage for j in journeys) / len(journeys), 1)
        if journeys
        else 0.0
    )
    return {
        "total_journeys": len(journeys),
        "active_journeys": sum(1 for j in journeys if j.status == "active"),
        "paused_journeys": sum(1 for j in journeys if j.status == "paused"),
        "completed_journeys": sum(1 for j in journeys if j.status == "completed"),
        "total_tasks": len(tasks),
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "overall_progress": avg_progress,
        "counts_by_category": by_cat,
    }


def serialize_journey_v1(db: Session, journey: CareJourney) -> dict[str, Any]:
    cat = db.query(CareJourneyCategory).filter(CareJourneyCategory.slug == journey.category).first()
    tasks = list(journey.tasks)
    completed = sum(1 for t in tasks if t.is_completed or t.status == "completed")
    pending = sum(1 for t in tasks if not t.is_completed and t.status in ("pending", "in_progress"))
    missed = sum(1 for t in tasks if t.status == "missed")
    skipped = sum(1 for t in tasks if t.status == "skipped")

    return {
        "id": journey.id,
        "user_id": journey.user_id,
        "title": journey.title,
        "description": journey.description or journey.request_text,
        "category": journey.category,
        "category_name": cat.name if cat else journey.category.replace("_", " ").title(),
        "category_icon": cat.icon if cat else "HeartPulse",
        "status": journey.status,
        "start_date": journey.start_date,
        "end_date": journey.end_date,
        "ai_plan": _safe_json_loads(journey.ai_plan_json, None),
        "ai_summary": journey.ai_summary,
        "progress_percentage": round(journey.progress_percentage, 1),
        "extraction_source": journey.extraction_source,
        "agents_used": _safe_json_loads(journey.agents_used_json, []),
        "reminder_preferences": _safe_json_loads(journey.reminder_preferences_json, {}),
        "task_counts": {
            "total": len(tasks),
            "completed": completed,
            "pending": pending,
            "missed": missed,
            "skipped": skipped,
        },
        "tasks": [
            {
                "id": t.id,
                "journey_id": t.journey_id,
                "user_id": t.user_id,
                "title": t.title,
                "description": t.description,
                "task_category": t.task_category,
                "due_at": _utc(t.due_at),
                "status": t.status,
                "is_completed": t.is_completed,
                "completed_at": _utc(t.completed_at),
                "priority": t.priority,
                "frequency": t.frequency,
                "reminder_enabled": t.reminder_enabled,
                "reminder_time": t.reminder_time,
                "order_index": t.order_index,
                "notes": t.notes,
                "created_at": _utc(t.created_at),
                "updated_at": _utc(t.updated_at),
            }
            for t in tasks
        ],
        "reminders": [
            {
                "id": r.id,
                "journey_id": r.journey_id,
                "task_id": r.task_id,
                "reminder_id": r.reminder_id,
                "title": r.title,
                "remind_at": _utc(r.remind_at),
                "reminder_type": r.reminder_type,
                "is_recurring": r.is_recurring,
                "recurrence_pattern": r.recurrence_pattern,
                "escalate_on_miss": r.escalate_on_miss,
                "status": r.status,
                "escalated_at": _utc(r.escalated_at),
            }
            for r in journey.journey_reminders
        ],
        "check_ins": [
            {
                "id": c.id,
                "journey_id": c.journey_id,
                "mood_score": c.mood_score,
                "energy_level": c.energy_level,
                "status_label": c.status_label,
                "notes": c.notes,
                "feedback": c.feedback,
                "ai_response": c.ai_response,
                "checked_in_at": _utc(c.checked_in_at),
            }
            for c in journey.check_ins
        ],
        "progress_history": [
            {
                "id": p.id,
                "journey_id": p.journey_id,
                "total_tasks": p.total_tasks,
                "completed_tasks": p.completed_tasks,
                "pending_tasks": p.pending_tasks,
                "missed_tasks": p.missed_tasks,
                "progress_percentage": p.progress_percentage,
                "milestone_note": p.milestone_note,
                "ai_recommendation": p.ai_recommendation,
                "recorded_at": _utc(p.recorded_at),
            }
            for p in journey.progress_logs[:15]
        ],
        "created_at": _utc(journey.created_at),
        "updated_at": _utc(journey.updated_at),
    }
