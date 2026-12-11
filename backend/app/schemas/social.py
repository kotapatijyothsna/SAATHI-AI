"""Social connection reminders, meetings, events, and 1-day-before reminder schemas."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

OccasionType = Literal["birthday", "call", "occasion"]
AttendanceStatus = Literal["pending", "attending", "not_attending"]


class SocialReminderCreate(BaseModel):
    contact_name: str = Field(..., min_length=1, max_length=150)
    occasion_type: OccasionType = "call"
    title: str = Field(..., min_length=1, max_length=200)
    event_date: date
    is_recurring_yearly: bool = False
    notes: Optional[str] = Field(default=None, max_length=500)


class SocialReminderUpdate(BaseModel):
    contact_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    occasion_type: Optional[OccasionType] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    event_date: Optional[date] = None
    is_recurring_yearly: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    is_completed: Optional[bool] = None


class SocialReminderOut(BaseModel):
    id: int
    user_id: int
    contact_name: str
    occasion_type: str
    title: str
    event_date: date
    is_recurring_yearly: bool
    notes: Optional[str] = None
    is_completed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SocialEventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    event_date: date
    event_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    location_or_link: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=1000)
    attendance_status: AttendanceStatus = "pending"
    reminder_at_event_time: bool = True


class SocialEventUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    event_date: Optional[date] = None
    event_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    location_or_link: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=1000)
    attendance_status: Optional[AttendanceStatus] = None
    reminder_at_event_time: Optional[bool] = None


class AttendanceUpdateRequest(BaseModel):
    attendance_status: AttendanceStatus


class EventReminderOut(BaseModel):
    id: int
    reminder_type: str
    scheduled_at: datetime
    sent: bool
    sent_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SocialEventOut(BaseModel):
    id: int
    user_id: int
    title: str
    description: Optional[str] = None
    event_date: date
    event_time: str
    location_or_link: Optional[str] = None
    notes: Optional[str] = None
    attendance_status: str
    reminder_at_event_time: bool
    event_reminders: list[EventReminderOut] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
