"""Chat Pydantic schemas."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class ChatActionOut(BaseModel):
    action_type: str
    agent: str
    success: bool
    message: str
    record_id: Optional[int] = None
    data: Optional[dict[str, Any]] = None


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    agents_used: list[str] = Field(default_factory=list)
    actions: list[ChatActionOut] = Field(default_factory=list)
    created_at: datetime


class ChatResponseOut(BaseModel):
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    response_language: str = "en"
    ai_configured: bool
    needs_clarification: bool = False
    agents_used: list[str] = Field(default_factory=list)
    executed_actions: list[ChatActionOut] = Field(default_factory=list)
    error: Optional[str] = None
