"""Import all SQLAlchemy models so Base.metadata registers every table."""

from backend.app.models.care_circle import (
    AuditLog,
    CareTask,
    FamilyMember,
    FamilyMessage,
    FamilyPermission,
)
from backend.app.models.chat import ChatMessage
from backend.app.models.companion import (
    DeliveryStatus,
    EmergencyEvent,
    EventReminder,
    NotificationDeliveryStatus,
    SafetyCheckin,
    SocialEvent,
    SocialReminder,
    SOSAlert,
    TrustedContact,
)
from backend.app.models.household import HouseholdTask, ShoppingListItem
from backend.app.models.journey import (
    CareJourney,
    CareJourneyCategory,
    CareJourneyCheckIn,
    CareJourneyProgress,
    CareJourneyReminder,
    CareJourneyTask,
    JourneyChangeProposal,
    JourneyStep,
)
from backend.app.models.medication import Medication, MedicationReminder
from backend.app.models.notification import Notification, NotificationPreferences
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
    "NotificationPreferences",
    "SafetyCheckin",
    "TrustedContact",
    "SocialReminder",
    "SocialEvent",
    "EventReminder",
    "Medication",
    "MedicationReminder",
    "EmergencyEvent",
    "SOSAlert",
    "DeliveryStatus",
    "NotificationDeliveryStatus",
    "FamilyMember",
    "FamilyPermission",
    "CareTask",
    "FamilyMessage",
    "AuditLog",
    "CareJourney",
    "CareJourneyCategory",
    "CareJourneyTask",
    "CareJourneyProgress",
    "CareJourneyCheckIn",
    "CareJourneyReminder",
    "JourneyStep",
    "JourneyChangeProposal",
]
