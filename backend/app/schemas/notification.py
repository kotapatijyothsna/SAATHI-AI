"""Notification, Email status, and NotificationPreferences Pydantic schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from backend.app.schemas.safety import DeliveryStatusOut


class NotificationOut(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    notification_type: str
    is_read: bool
    is_test: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TestEmailRequest(BaseModel):
    recipient_email: Optional[EmailStr] = None
    recipient_name: Optional[str] = Field(default=None, max_length=150)


class TestEmailResponse(BaseModel):
    success: bool
    delivery_state: str
    message: str
    delivery_status: DeliveryStatusOut


class EmailSettingsUpdate(BaseModel):
    notifications_enabled: bool


class EmailStatusResponse(BaseModel):
    email_configured: bool
    email_provider: str = "resend"
    whatsapp_configured: bool = False
    sender_email: Optional[str] = None
    sender_domain_mode: str = "unconfigured"
    sender_notice: Optional[str] = None
    notifications_enabled: bool
    recent_deliveries: list[DeliveryStatusOut] = []


class NotificationPreferencesOut(BaseModel):
    sound_enabled: bool = True
    sound_volume: float = 0.7
    email_enabled: bool = True
    whatsapp_enabled: bool = False
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class NotificationPreferencesUpdate(BaseModel):
    sound_enabled: Optional[bool] = None
    sound_volume: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    email_enabled: Optional[bool] = None
    whatsapp_enabled: Optional[bool] = None
