"""Safety check-in, trusted contacts (Email + WhatsApp), SOS GPS, and nearby emergency facility schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

PreferredChannel = Literal["email", "whatsapp", "both"]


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
    preferred_channels: PreferredChannel = "email"
    notify_consent: bool = False
    is_primary: bool = False


class TrustedContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    relationship_label: Optional[str] = Field(default=None, max_length=80)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    preferred_channels: Optional[PreferredChannel] = None
    notify_consent: Optional[bool] = None
    is_primary: Optional[bool] = None


class TrustedContactOut(BaseModel):
    id: int
    user_id: int
    name: str
    relationship_label: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    preferred_channels: str = "email"
    email_verified: bool = False
    phone_verified: bool = False
    notify_consent: bool
    is_primary: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class EmergencyTriggerRequest(BaseModel):
    is_test_mode: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=500)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    location_accuracy_meters: Optional[float] = Field(default=None, ge=0.0)
    selected_contact_ids: Optional[list[int]] = None


class LocationUpdateRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    location_accuracy_meters: Optional[float] = Field(default=None, ge=0.0)


class AcknowledgeRequest(BaseModel):
    acknowledged_by_name: Optional[str] = Field(default=None, max_length=150)


class DeliveryStatusOut(BaseModel):
    id: int
    user_id: int
    emergency_event_id: Optional[int] = None
    checkin_id: Optional[int] = None
    trusted_contact_id: Optional[int] = None
    contact_name: str
    recipient_address: Optional[str] = None
    channel: str
    delivery_state: str
    acknowledged: bool
    acknowledged_at: Optional[datetime] = None
    detail: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class EmergencyEventOut(BaseModel):
    id: int
    user_id: int
    trigger_source: str
    status: str
    is_test_mode: bool
    notes: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_accuracy_meters: Optional[float] = None
    maps_url: Optional[str] = None
    acknowledged_by_name: Optional[str] = None
    triggered_at: datetime
    cancelled_at: Optional[datetime] = None
    acknowledged_at: Optional[datetime] = None
    deliveries: list[DeliveryStatusOut] = []

    model_config = {"from_attributes": True}


class SafetySettingsOut(BaseModel):
    emergency_escalation_enabled: bool
    escalation_delay_minutes: int
    sos_test_mode_default: bool


class SafetySettingsUpdate(BaseModel):
    emergency_escalation_enabled: Optional[bool] = None
    escalation_delay_minutes: Optional[int] = Field(default=None, ge=1, le=240)
    sos_test_mode_default: Optional[bool] = None


class NearbyFacilityOut(BaseModel):
    name: str
    category: str
    address: str
    distance_meters: int
    distance_km: float
    phone: Optional[str] = None
    latitude: float
    longitude: float
    directions_url: str
    source: str


class NearbyFacilitiesResponse(BaseModel):
    latitude: float
    longitude: float
    radius_meters: int
    provider: str
    facilities: list[NearbyFacilityOut] = []
    error: Optional[str] = None
    safety_note: str
