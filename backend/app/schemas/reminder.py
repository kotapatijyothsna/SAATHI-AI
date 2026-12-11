"""Reminder Pydantic schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

ReminderCategory = Literal["general", "medication", "appointment", "water"]
RecurrencePattern = Literal["daily", "weekly", "hourly"]


class ReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    category: ReminderCategory = "general"
    remind_at: datetime
    is_recurring: bool = False
    recurrence_pattern: Optional[RecurrencePattern] = None


class ReminderUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    category: Optional[ReminderCategory] = None
    remind_at: Optional[datetime] = None
    is_recurring: Optional[bool] = None
    recurrence_pattern: Optional[RecurrencePattern] = None
    is_completed: Optional[bool] = None


class ReminderOut(BaseModel):
    id: int
    user_id: int
    title: str
    description: Optional[str] = None
    category: str
    remind_at: datetime
    is_recurring: bool
    recurrence_pattern: Optional[str] = None
    is_completed: bool
    completed_at: Optional[datetime] = None
    notified: bool
    created_at: datetime

    model_config = {"from_attributes": True}
