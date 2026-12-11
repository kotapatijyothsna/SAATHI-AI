"""Notification Pydantic schemas."""

from datetime import datetime

from pydantic import BaseModel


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
