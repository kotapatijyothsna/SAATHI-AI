"""Import all SQLAlchemy models so Base.metadata registers every table."""

from backend.app.models.chat import ChatMessage
from backend.app.models.companion import (
    SafetyCheckin,
    SocialReminder,
    TrustedContact,
    UserMemory,
)
from backend.app.models.household import HouseholdTask, ShoppingListItem
from backend.app.models.notification import Notification
from backend.app.models.reminder import Reminder
from backend.app.models.routine import RoutineTask
from backend.app.models.user import User, UserProfile

__all__ = [
    "User",
    "UserProfile",
    "Reminder",
    "RoutineTask",
    "HouseholdTask",
    "ShoppingListItem",
    "ChatMessage",
    "Notification",
    "SafetyCheckin",
    "TrustedContact",
    "SocialReminder",
    "UserMemory",
]
