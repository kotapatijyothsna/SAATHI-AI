"""Dedicated Voice Assistant endpoints independent of normal text chat."""

import tempfile
import time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from agents.main_agent import MainAgent, needs_specialist_routing
from agents.schemas.agent_schemas import AgentAction
from agents.tools.gemini_client import gemini_client
from agents.voice_agent import VoiceAgent
from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.middleware.auth import get_current_user
from backend.app.middleware.rate_limit import limiter
from backend.app.models.user import User
from backend.app.schemas.chat import ChatActionOut, ProposedActionItem
from backend.app.schemas.voice import (
    VoiceAssistOut,
    VoiceAssistRequest,
    VoiceChatOut,
    VoiceConfirmRequest,
    VoiceTranscribeOut,
)
from backend.app.services import chat_service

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


@router.post("/command", response_model=VoiceAssistOut)
@limiter.limit("30/minute")
async def voice_command(
    request: Request,
    payload: VoiceAssistRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Voice-to-action parity: routes action requests with repeat-before-save confirmation, else VoiceAgent Q&A."""
    started = time.perf_counter()
    clean = payload.transcript.strip()
    if not needs_specialist_routing(clean):
        agent = _get_voice_agent()
        history_dicts = [{"role": h.role, "content": h.content} for h in payload.history]
        res = await agent.generate_voice_reply_async(
            transcript=clean,
            language=payload.language,
            history=history_dicts,
            user_name=current_user.full_name,
        )
        return VoiceAssistOut(
            transcript=clean,
            reply=res["reply"],
            response_language=res["response_language"],
            ai_configured=res["ai_configured"],
            latency_ms=res["latency_ms"],
            error=res["error"],
        )

    settings = get_settings()
    gemini_client.refresh_config(api_key=settings.GEMINI_API_KEY, model_name=settings.GEMINI_MODEL)
    main_agent = MainAgent()
    context = chat_service._build_user_context(db, current_user, lightweight=False)
    if payload.language in ("en", "te"):
        context["user"]["preferred_language"] = payload.language

    plan, orchestrator_result, early_response = await main_agent.plan_and_delegate_async(clean, context)
    latency_ms = round((time.perf_counter() - started) * 1000)

    if early_response is not None:
        return VoiceAssistOut(
            transcript=clean,
            reply=early_response.reply,
            response_language=early_response.response_language,
            ai_configured=early_response.ai_configured,
            latency_ms=latency_ms,
            error=early_response.error,
        )

    assert orchestrator_result is not None
    resp_lang = plan.response_language if plan else ("te" if payload.language == "te" else "en")
    write_actions = [a for a in orchestrator_result.proposed_actions if a.action_type in chat_service.WRITE_ACTION_TYPES]

    if write_actions:
        proposed = [
            ProposedActionItem(
                action_type=a.action_type,
                agent=a.agent,
                payload=a.payload,
                summary=a.summary,
                confirmation_text=chat_service._describe_action_for_confirmation(a, resp_lang),
            )
            for a in orchestrator_result.proposed_actions
        ]
        summary_lines = "; ".join(p.confirmation_text for p in proposed)
        if resp_lang == "te":
            reply = f"సేవ్ చేయడానికి ముందు దయచేసి నిర్ధారించండి: {summary_lines}"
        else:
            reply = f"Please confirm these details before I save: {summary_lines}"
        return VoiceAssistOut(
            transcript=clean,
            reply=reply,
            response_language=resp_lang,
            ai_configured=True,
            pending_confirmation=True,
            proposed_actions=proposed,
            latency_ms=latency_ms,
        )

    tz_name = context["timezone"]
    executed = [chat_service._execute_action(db, current_user, a, tz_name) for a in orchestrator_result.proposed_actions]
    final = main_agent.finalize_response(clean, orchestrator_result, executed, response_language=resp_lang)
    return VoiceAssistOut(
        transcript=clean,
        reply=final.reply,
        response_language=final.response_language,
        ai_configured=final.ai_configured,
        executed_actions=[ChatActionOut(**a.model_dump()) for a in executed],
        latency_ms=latency_ms,
        error=final.error,
    )


@router.post("/confirm", response_model=VoiceAssistOut)
@limiter.limit("30/minute")
def voice_confirm(
    request: Request,
    payload: VoiceConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute user-confirmed (and optionally corrected) voice actions without polluting chat history."""
    settings = get_settings()
    tz_name = current_user.profile.timezone if current_user.profile and current_user.profile.timezone else settings.TIMEZONE
    executed = []
    for item in payload.actions:
        action = AgentAction(
            action_type=item.action_type,  # type: ignore[arg-type]
            agent=item.agent,  # type: ignore[arg-type]
            payload=item.payload,
            summary=item.summary,
        )
        executed.append(chat_service._execute_action(db, current_user, action, tz_name))

    succeeded = [a for a in executed if a.success]
    failed = [a for a in executed if not a.success]
    if payload.response_language == "te":
        parts = []
        if succeeded:
            parts.append("సేవ్ చేయబడింది: " + "; ".join(a.message for a in succeeded))
        if failed:
            parts.append("సేవ్ చేయలేకపోయాము: " + "; ".join(a.message for a in failed))
        reply = "\n".join(parts) or "పూర్తయింది."
    else:
        parts = []
        if succeeded:
            parts.append("Confirmed and saved: " + "; ".join(a.message for a in succeeded))
        if failed:
            parts.append("Could not save: " + "; ".join(a.message for a in failed))
        reply = "\n".join(parts) or "Confirmed."

    return VoiceAssistOut(
        transcript=payload.original_transcript,
        reply=reply,
        response_language=payload.response_language,
        ai_configured=settings.is_gemini_configured(),
        executed_actions=[ChatActionOut(**a.model_dump()) for a in executed],
    )
