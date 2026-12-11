"""HouseholdTask and ShoppingListItem Pydantic schemas."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

HouseholdCategory = Literal["chore", "cleaning", "bill", "grocery", "maintenance"]
HouseholdRecurrence = Literal["daily", "weekly", "monthly"]


class HouseholdTaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    category: HouseholdCategory = "chore"
    due_date: Optional[date] = None
    is_recurring: bool = False
    recurrence_pattern: Optional[HouseholdRecurrence] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class HouseholdTaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[HouseholdCategory] = None
    due_date: Optional[date] = None
    is_recurring: Optional[bool] = None
    recurrence_pattern: Optional[HouseholdRecurrence] = None
    notes: Optional[str] = Field(default=None, max_length=1000)
    is_completed: Optional[bool] = None


class HouseholdTaskOut(BaseModel):
    id: int
    user_id: int
    title: str
    category: str
    due_date: Optional[date] = None
    is_recurring: bool
    recurrence_pattern: Optional[str] = None
    notes: Optional[str] = None
    is_completed: bool
    completed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ShoppingItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    quantity: str = Field(default="1", max_length=60)
    category: str = Field(default="groceries", max_length=60)


class ShoppingItemUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    quantity: Optional[str] = Field(default=None, max_length=60)
    category: Optional[str] = Field(default=None, max_length=60)
    is_purchased: Optional[bool] = None


class ShoppingItemOut(BaseModel):
    id: int
    user_id: int
    name: str
    quantity: str
    category: str
    is_purchased: bool
    created_at: datetime

    model_config = {"from_attributes": True}
