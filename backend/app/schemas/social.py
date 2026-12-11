"""Social connection reminder Pydantic schemas."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

OccasionType = Literal["birthday", "call", "occasion"]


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
