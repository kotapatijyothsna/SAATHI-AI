"""Authentication and User Profile Pydantic schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

FontScale = Literal["normal", "large", "xlarge"]


class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    preferred_language: str = Field(default="en", max_length=20)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    living_situation: Optional[str] = Field(default=None, max_length=100)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileOut(BaseModel):
    preferred_language: str
    timezone: str
    living_situation: Optional[str] = None
    phone_number: Optional[str] = None
    bio: Optional[str] = None
    notifications_enabled: bool
    font_scale: str = "normal"
    high_contrast: bool = False
    captions_enabled: bool = True
    speech_rate: float = 1.0
    elderly_mode: bool = False
    low_literacy_mode: bool = False
    emergency_escalation_enabled: bool = False
    escalation_delay_minutes: int = 15
    sos_test_mode_default: bool = True
    home_address: Optional[str] = None
    preferred_hospital: Optional[str] = None
    emergency_medical_notes: Optional[str] = None
    share_address_in_emergency: bool = True
    share_medical_notes_in_emergency: bool = False
    monitoring_enabled: bool = True
    location_sharing_enabled: bool = True
    safety_paused: bool = False
    safety_paused_until: Optional[datetime] = None
    safety_pause_reason: Optional[str] = None
    share_daily_summary: bool = False

    model_config = {"from_attributes": True}


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    preferred_language: Optional[str] = Field(default=None, max_length=20)
    timezone: Optional[str] = Field(default=None, max_length=64)
    living_situation: Optional[str] = Field(default=None, max_length=100)
    phone_number: Optional[str] = Field(default=None, max_length=30)
    bio: Optional[str] = Field(default=None, max_length=500)
    notifications_enabled: Optional[bool] = None
    font_scale: Optional[FontScale] = None
    high_contrast: Optional[bool] = None
    captions_enabled: Optional[bool] = None
    speech_rate: Optional[float] = Field(default=None, ge=0.6, le=1.6)
    elderly_mode: Optional[bool] = None
    low_literacy_mode: Optional[bool] = None
    emergency_escalation_enabled: Optional[bool] = None
    escalation_delay_minutes: Optional[int] = Field(default=None, ge=1, le=240)
    sos_test_mode_default: Optional[bool] = None
    home_address: Optional[str] = Field(default=None, max_length=500)
    preferred_hospital: Optional[str] = Field(default=None, max_length=200)
    emergency_medical_notes: Optional[str] = Field(default=None, max_length=500)
    share_address_in_emergency: Optional[bool] = None
    share_medical_notes_in_emergency: Optional[bool] = None
    monitoring_enabled: Optional[bool] = None
    location_sharing_enabled: Optional[bool] = None
    safety_paused: Optional[bool] = None
    safety_paused_until: Optional[datetime] = None
    safety_pause_reason: Optional[str] = Field(default=None, max_length=255)
    share_daily_summary: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime
    profile: Optional[UserProfileOut] = None

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
