"""Voice transcription and dedicated Voice Agent Pydantic schemas."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.chat import ChatResponseOut


class VoiceTranscribeOut(BaseModel):
    success: bool
    text: str = ""
    detected_language: str = "en"
    language_probability: float = 0.0
    duration_seconds: Optional[float] = None
    model_name: str = "small"
    error: Optional[str] = None


class VoiceTurnItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class VoiceAssistRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=4000)
    language: str = Field(default="auto", max_length=10)
    history: list[VoiceTurnItem] = Field(default_factory=list)


class VoiceAssistOut(BaseModel):
    transcript: str
    reply: str
    response_language: Literal["en", "te"] = "en"
    ai_configured: bool = True
    latency_ms: Optional[int] = None
    error: Optional[str] = None


class VoiceChatOut(BaseModel):
    transcription: VoiceTranscribeOut
    assist: Optional[VoiceAssistOut] = None
    chat: Optional[ChatResponseOut] = None
