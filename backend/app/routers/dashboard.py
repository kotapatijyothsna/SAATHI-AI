"""Dashboard summary endpoint."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.models.notification import Notification
from backend.app.models.user import User
from backend.app.schemas.dashboard import DashboardSummaryOut
from backend.app.schemas.household import HouseholdTaskOut, ShoppingItemOut
from backend.app.schemas.medication import MedicationReminderOut
from backend.app.schemas.reminder import ReminderOut
from backend.app.schemas.routine import RoutineOut
from backend.app.schemas.social import SocialEventOut
from backend.app.services import (
    household_service,
    medication_service,
    reminder_service,
    routine_service,
    safety_service,
    social_service,
)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _time_greeting(hour: int, name: str) -> str:
    first_name = name.split()[0] if name.strip() else "Friend"
    if hour < 12:
        return f"Good morning, {first_name}"
    if hour < 17:
        return f"Good afternoon, {first_name}"
    return f"Good evening, {first_name}"


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    tz_name = (
        current_user.profile.timezone
        if current_user.profile and current_user.profile.timezone
        else settings.TIMEZONE
    )
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("UTC")

    local_now = datetime.now(tz)

    all_reminders = reminder_service.list_reminders(db, current_user.id)
    upcoming_reminders = [r for r in all_reminders if not r.is_completed]
    completed_reminders = [r for r in all_reminders if r.is_completed]

    routine_tasks = routine_service.list_routine_tasks(db, current_user.id)
    completed_routines = sum(1 for t in routine_tasks if t.is_completed)
    pending_routines = len(routine_tasks) - completed_routines
    routine_progress = (
        round((completed_routines / len(routine_tasks)) * 100) if routine_tasks else 0
    )

    household_tasks = household_service.list_household_tasks(db, current_user.id)
    pending_household = [h for h in household_tasks if not h.is_completed]

    shopping_items = household_service.list_shopping_items(db, current_user.id)
    remaining_shopping = sum(1 for s in shopping_items if not s.is_purchased)

    unread_notifications = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .count()
    )

    checkins = safety_service.list_checkins(db, current_user.id)
    pending_checkins = [c for c in checkins if c.status in ("pending", "test")]
    if pending_checkins:
        latest = pending_checkins[0]
        safety_status = (
            f"Test mode check-in pending: {latest.label}"
            if latest.is_test_mode
            else f"Pending check-in: {latest.label}"
        )
    elif checkins:
        safety_status = f"Last check-in: {checkins[0].status}"
    else:
        safety_status = "No check-ins scheduled"

    upcoming_med_rems = medication_service.list_medication_reminders(
        db, current_user.id, status_filter="upcoming", limit=5
    )
    med_outs = [
        MedicationReminderOut(
            id=mr.id,
            user_id=mr.user_id,
            medication_id=mr.medication_id,
            medication_name=mr.medication.name if mr.medication else "Medication",
            tablets_per_dose=mr.medication.tablets_per_dose if mr.medication else 1,
            dosage_instructions=mr.medication.dosage_instructions if mr.medication else "",
            scheduled_at=mr.scheduled_at,
            status=mr.status,
            completed_at=mr.completed_at,
            notified=mr.notified,
            created_at=mr.created_at,
        )
        for mr in upcoming_med_rems
    ]

    today_local = local_now.date()
    upcoming_events = [
        ev
        for ev in social_service.list_social_events(db, current_user.id)
        if ev.event_date >= today_local and ev.attendance_status != "not_attending"
    ][:5]

    return DashboardSummaryOut(
        greeting=_time_greeting(local_now.hour, current_user.full_name),
        current_date=local_now.strftime("%A, %B %d, %Y"),
        user_name=current_user.full_name,
        ai_configured=settings.is_gemini_configured(),
        total_reminders=len(all_reminders),
        upcoming_reminders_count=len(upcoming_reminders),
        completed_reminders_count=len(completed_reminders),
        total_routine_tasks=len(routine_tasks),
        completed_routine_tasks=completed_routines,
        pending_routine_tasks=pending_routines,
        routine_progress_percent=routine_progress,
        pending_household_tasks=len(pending_household),
        shopping_items_remaining=remaining_shopping,
        unread_notifications_count=unread_notifications,
        safety_status=safety_status,
        upcoming_reminders=[ReminderOut.model_validate(r) for r in upcoming_reminders[:5]],
        routine_tasks=[RoutineOut.model_validate(t) for t in routine_tasks[:8]],
        pending_household=[HouseholdTaskOut.model_validate(h) for h in pending_household[:5]],
        shopping_items=[ShoppingItemOut.model_validate(s) for s in shopping_items[:8]],
        upcoming_medications=med_outs,
        upcoming_events=[SocialEventOut.model_validate(e) for e in upcoming_events],
        generated_at=datetime.now(timezone.utc),
    )
