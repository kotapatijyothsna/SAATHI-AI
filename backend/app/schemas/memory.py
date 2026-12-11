"""Consent-based Personal Memory Pydantic schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    category: str = Field(default="preference", min_length=1, max_length=50)
    key: str = Field(..., min_length=1, max_length=120)
    value: str = Field(..., min_length=1, max_length=1000)
    user_approved: bool = True


class MemoryUpdate(BaseModel):
    category: Optional[str] = Field(default=None, min_length=1, max_length=50)
    key: Optional[str] = Field(default=None, min_length=1, max_length=120)
    value: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    user_approved: Optional[bool] = None


class MemoryOut(BaseModel):
    id: int
    user_id: int
    category: str
    key: str
    value: str
    user_approved: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MemoryConsentUpdate(BaseModel):
    memory_consent: bool


class MemoryListResponse(BaseModel):
    memory_consent: bool
    memories: list[MemoryOut]
