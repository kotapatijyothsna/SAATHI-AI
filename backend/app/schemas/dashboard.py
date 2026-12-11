"""Dashboard summary Pydantic schema."""

from datetime import datetime

from pydantic import BaseModel

from backend.app.schemas.household import HouseholdTaskOut, ShoppingItemOut
from backend.app.schemas.medication import MedicationReminderOut
from backend.app.schemas.reminder import ReminderOut
from backend.app.schemas.routine import RoutineOut
from backend.app.schemas.social import SocialEventOut


class DashboardSummaryOut(BaseModel):
    greeting: str
    current_date: str
    user_name: str
    ai_configured: bool
    total_reminders: int
    upcoming_reminders_count: int
    completed_reminders_count: int
    total_routine_tasks: int
    completed_routine_tasks: int
    pending_routine_tasks: int
    routine_progress_percent: int
    pending_household_tasks: int
    shopping_items_remaining: int
    unread_notifications_count: int
    safety_status: str
    upcoming_reminders: list[ReminderOut]
    routine_tasks: list[RoutineOut]
    pending_household: list[HouseholdTaskOut]
    shopping_items: list[ShoppingItemOut]
    upcoming_medications: list[MedicationReminderOut] = []
    upcoming_events: list[SocialEventOut] = []
    generated_at: datetime
