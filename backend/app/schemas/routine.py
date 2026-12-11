"""RoutineTask Pydantic schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

RoutineType = Literal["morning", "evening", "daily"]


class RoutineCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    routine_type: RoutineType = "daily"
    scheduled_time: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    is_recurring: bool = True
    sort_order: int = 0


class RoutineUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    routine_type: Optional[RoutineType] = None
    scheduled_time: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    is_recurring: Optional[bool] = None
    is_completed: Optional[bool] = None
    sort_order: Optional[int] = None


class RoutineOut(BaseModel):
    id: int
    user_id: int
    title: str
    description: Optional[str] = None
    routine_type: str
    scheduled_time: Optional[str] = None
    is_recurring: bool
    is_completed: bool
    completed_at: Optional[datetime] = None
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}
