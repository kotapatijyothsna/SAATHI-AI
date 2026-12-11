"""Voice transcription Pydantic schemas."""

from typing import Optional

from pydantic import BaseModel

from backend.app.schemas.chat import ChatResponseOut


class VoiceTranscribeOut(BaseModel):
    success: bool
    text: str = ""
    detected_language: str = "en"
    language_probability: float = 0.0
    duration_seconds: Optional[float] = None
    model_name: str = "small"
    error: Optional[str] = None


class VoiceChatOut(BaseModel):
    transcription: VoiceTranscribeOut
    chat: Optional[ChatResponseOut] = None
