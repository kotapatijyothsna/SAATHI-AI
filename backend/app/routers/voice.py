"""Multilingual Voice transcription and interaction endpoints (faster-whisper CPU INT8)."""

import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from agents.voice_agent import VoiceAgent
from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.middleware.rate_limit import limiter
from backend.app.models.user import User
from backend.app.schemas.voice import VoiceChatOut, VoiceTranscribeOut
from backend.app.services import chat_service

router = APIRouter(prefix="/api/voice", tags=["Voice Assistant"])


def _get_voice_agent() -> VoiceAgent:
    settings = get_settings()
    return VoiceAgent(
        model_size=settings.WHISPER_MODEL,
        device=settings.WHISPER_DEVICE,
        compute_type=settings.WHISPER_COMPUTE_TYPE,
    )


@router.get("/status")
def voice_status():
    settings = get_settings()
    return {
        "enabled": settings.ENABLE_LOCAL_WHISPER,
        "whisper_model": settings.WHISPER_MODEL,
        "whisper_device": settings.WHISPER_DEVICE,
        "whisper_compute_type": settings.WHISPER_COMPUTE_TYPE,
        "model_loaded": VoiceAgent.is_model_loaded(),
        "supported_languages": ["en", "te", "auto"],
    }


async def _run_transcription(file: UploadFile, language: Optional[str]) -> VoiceTranscribeOut:
    settings = get_settings()
    if not settings.ENABLE_LOCAL_WHISPER:
        return VoiceTranscribeOut(
            success=False,
            model_name=settings.WHISPER_MODEL,
            error=(
                "Local Whisper speech-to-text is disabled on this server tier to conserve memory. "
                "Please use text chat or connect a dedicated speech worker."
            ),
        )

    agent = _get_voice_agent()
    raw_bytes = await file.read()
    validation_error = agent.validate_audio_upload(file.filename, len(raw_bytes))
    if validation_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=validation_error)

    suffix = Path(file.filename or "recording.webm").suffix.lower() or ".webm"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw_bytes)
            temp_path = tmp.name

        result = agent.transcribe_file(temp_path, language_hint=language)
        return VoiceTranscribeOut(**result.model_dump())
    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)


@router.post("/transcribe", response_model=VoiceTranscribeOut)
@limiter.limit("15/minute")
async def transcribe_audio(
    request: Request,
    file: UploadFile = File(...),
    language: Optional[str] = Form(default="auto"),
    current_user: User = Depends(get_current_user),
):
    return await _run_transcription(file, language)


@router.post("/chat", response_model=VoiceChatOut)
@limiter.limit("15/minute")
async def voice_chat(
    request: Request,
    file: UploadFile = File(...),
    language: Optional[str] = Form(default="auto"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    transcription = await _run_transcription(file, language)
    if not transcription.success or not transcription.text.strip():
        return VoiceChatOut(transcription=transcription, chat=None)

    chat_response = chat_service.process_chat_message(db, current_user, transcription.text)
    return VoiceChatOut(transcription=transcription, chat=chat_response)
