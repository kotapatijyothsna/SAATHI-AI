"""Dedicated Voice Assistant endpoints independent of normal text chat."""

import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from agents.tools.gemini_client import gemini_client
from agents.voice_agent import VoiceAgent
from backend.app.config import get_settings
from backend.app.middleware.auth import get_current_user
from backend.app.middleware.rate_limit import limiter
from backend.app.models.user import User
from backend.app.schemas.voice import (
    VoiceAssistOut,
    VoiceAssistRequest,
    VoiceChatOut,
    VoiceTranscribeOut,
)

router = APIRouter(prefix="/api/voice", tags=["Voice Assistant"])


def _get_voice_agent() -> VoiceAgent:
    settings = get_settings()
    gemini_client.refresh_config(api_key=settings.GEMINI_API_KEY, model_name=settings.GEMINI_MODEL)
    return VoiceAgent(
        model_size=settings.WHISPER_MODEL,
        device=settings.WHISPER_DEVICE,
        compute_type=settings.WHISPER_COMPUTE_TYPE,
        llm_client=gemini_client,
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
        "ai_configured": settings.is_gemini_configured(),
        "supported_languages": ["en", "te", "auto"],
    }


async def _run_transcription(file: UploadFile, language: Optional[str]) -> VoiceTranscribeOut:
    settings = get_settings()
    if not settings.ENABLE_LOCAL_WHISPER:
        return VoiceTranscribeOut(
            success=False,
            model_name=settings.WHISPER_MODEL,
            error=(
                "Local Whisper speech-to-text is disabled on this server tier. "
                "Use browser speech recognition or text input."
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


@router.post("/assist", response_model=VoiceAssistOut)
@limiter.limit("30/minute")
async def voice_assist(
    request: Request,
    payload: VoiceAssistRequest,
    current_user: User = Depends(get_current_user),
):
    """Process recognized speech directly through VoiceAgent without touching chat history."""
    agent = _get_voice_agent()
    history_dicts = [{"role": h.role, "content": h.content} for h in payload.history]
    res = await agent.generate_voice_reply_async(
        transcript=payload.transcript.strip(),
        language=payload.language,
        history=history_dicts,
        user_name=current_user.full_name,
    )
    return VoiceAssistOut(
        transcript=payload.transcript.strip(),
        reply=res["reply"],
        response_language=res["response_language"],
        ai_configured=res["ai_configured"],
        latency_ms=res["latency_ms"],
        error=res["error"],
    )


@router.post("/chat", response_model=VoiceChatOut)
@limiter.limit("15/minute")
async def voice_chat(
    request: Request,
    file: UploadFile = File(...),
    language: Optional[str] = Form(default="auto"),
    current_user: User = Depends(get_current_user),
):
    """Audio -> faster-whisper -> VoiceAgent fast direct reply (separate from text chat)."""
    transcription = await _run_transcription(file, language)
    if not transcription.success or not transcription.text.strip():
        return VoiceChatOut(transcription=transcription, assist=None, chat=None)

    agent = _get_voice_agent()
    target_lang = language if language in ("en", "te") else transcription.detected_language
    res = await agent.generate_voice_reply_async(
        transcript=transcription.text,
        language=target_lang or "auto",
        history=[],
        user_name=current_user.full_name,
    )
    assist_out = VoiceAssistOut(
        transcript=transcription.text,
        reply=res["reply"],
        response_language=res["response_language"],
        ai_configured=res["ai_configured"],
        latency_ms=res["latency_ms"],
        error=res["error"],
    )
    return VoiceChatOut(transcription=transcription, assist=assist_out, chat=None)
