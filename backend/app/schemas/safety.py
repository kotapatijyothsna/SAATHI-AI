"""Safety check-in and trusted contact Pydantic schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class SafetyCheckinCreate(BaseModel):
    label: str = Field(default="Daily Check-in", min_length=1, max_length=150)
    scheduled_at: datetime
    grace_period_minutes: int = Field(default=30, ge=1, le=1440)
    is_test_mode: bool = False
    notes: Optional[str] = Field(default=None, max_length=500)


class SafetyCheckinOut(BaseModel):
    id: int
    user_id: int
    label: str
    scheduled_at: datetime
    grace_period_minutes: int
    status: str
    confirmed_at: Optional[datetime] = None
    is_test_mode: bool
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TrustedContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    relationship_label: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    notify_consent: bool = False
    is_primary: bool = False


class TrustedContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    relationship_label: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    notify_consent: Optional[bool] = None
    is_primary: Optional[bool] = None


class TrustedContactOut(BaseModel):
    id: int
    user_id: int
    name: str
    relationship_label: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    notify_consent: bool
    is_primary: bool
    created_at: datetime

    model_config = {"from_attributes": True}
