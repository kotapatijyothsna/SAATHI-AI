"""Chat Pydantic schemas."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    require_confirmation: bool = False


class ProposedActionItem(BaseModel):
    action_type: str
    agent: str
    payload: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""
    confirmation_text: str = ""


class ChatConfirmRequest(BaseModel):
    original_message: str = Field(default="Confirmed action", max_length=4000)
    response_language: str = "en"
    actions: list[ProposedActionItem] = Field(default_factory=list)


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
    pending_confirmation: bool = False
    confirmation_prompt: Optional[str] = None
    proposed_actions: list[ProposedActionItem] = Field(default_factory=list)
    agents_used: list[str] = Field(default_factory=list)
    executed_actions: list[ChatActionOut] = Field(default_factory=list)
    latency_ms: Optional[int] = None
    error: Optional[str] = None
