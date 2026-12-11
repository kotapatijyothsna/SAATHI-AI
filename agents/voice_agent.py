"""Dedicated Voice Agent for SAATHI AI (STT + fast direct AI voice response)."""

from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Literal, Optional

from agents.prompts.system_prompts import VOICE_ASSISTANT_PROMPT
from agents.schemas.agent_schemas import SpecialistAgentOutput, VoiceTranscriptionResult
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.voice")

ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4", ".flac"}
MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB
SUPPORTED_LANGUAGES = {"en", "te"}


def _has_telugu_script(text: str) -> bool:
    return any("\u0c00" <= ch <= "\u0c7f" for ch in (text or ""))


class VoiceAgent:
    """Dedicated voice-processing agent using cached faster-whisper + shared Gemini client."""

    name = "voice"

    _model_lock = threading.Lock()
    _transcribe_semaphore = threading.BoundedSemaphore(1)
    _model_instance: Any = None
    _loaded_signature: Optional[tuple[str, str, str]] = None

    def __init__(
        self,
        model_size: Optional[str] = None,
        device: Optional[str] = None,
        compute_type: Optional[str] = None,
        llm_client: Optional[GeminiClientWrapper] = None,
    ):
        self.model_size = (model_size or os.getenv("WHISPER_MODEL", "small")).strip()
        self.device = (device or os.getenv("WHISPER_DEVICE", "cpu")).strip()
        self.compute_type = (compute_type or os.getenv("WHISPER_COMPUTE_TYPE", "int8")).strip()
        # Reuse the application's shared Gemini client — never initialize a new LLM per request.
        self.llm_client = llm_client or gemini_client

    @classmethod
    def get_model(cls, model_size: str = "small", device: str = "cpu", compute_type: str = "int8"):
        """Load faster-whisper model once and reuse across requests."""
        sig = (model_size, device, compute_type)
        if cls._model_instance is not None and cls._loaded_signature == sig:
            return cls._model_instance

        with cls._model_lock:
            if cls._model_instance is not None and cls._loaded_signature == sig:
                return cls._model_instance

            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            from faster_whisper import WhisperModel

            logger.info(
                "Loading faster-whisper model='%s' device='%s' compute_type='%s'...",
                model_size,
                device,
                compute_type,
            )
            cls._model_instance = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
                cpu_threads=min(4, os.cpu_count() or 4),
            )
            cls._loaded_signature = sig
            return cls._model_instance

    @classmethod
    def is_model_loaded(cls) -> bool:
        return cls._model_instance is not None

    @staticmethod
    def validate_audio_upload(filename: Optional[str], size_bytes: int) -> Optional[str]:
        if size_bytes <= 0:
            return "Audio recording is empty. Please speak clearly and try again."
        if size_bytes > MAX_AUDIO_BYTES:
            return f"Audio file exceeds the {MAX_AUDIO_BYTES // (1024 * 1024)} MB limit."
        ext = Path(filename or "recording.webm").suffix.lower()
        if ext not in ALLOWED_AUDIO_EXTENSIONS:
            return f"Unsupported audio format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}."
        return None

    def transcribe_file(
        self,
        audio_path: str,
        language_hint: Optional[str] = None,
    ) -> VoiceTranscriptionResult:
        """Transcribe an audio file in English or Telugu using CPU INT8 Whisper Small."""
        hint = (language_hint or "").strip().lower()
        whisper_lang = hint if hint in SUPPORTED_LANGUAGES else None

        acquired = self._transcribe_semaphore.acquire(timeout=30)
        if not acquired:
            return VoiceTranscriptionResult(
                success=False,
                model_name=self.model_size,
                error="Voice engine is busy processing another recording. Please try again in a moment.",
            )

        try:
            model = self.get_model(self.model_size, self.device, self.compute_type)
            segments, info = model.transcribe(
                audio_path,
                language=whisper_lang,
                beam_size=3,
                vad_filter=True,
                task="transcribe",
            )
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            detected_lang = getattr(info, "language", None) or (whisper_lang or "en")
            prob = float(getattr(info, "language_probability", 0.0) or 0.0)
            duration = getattr(info, "duration", None)

            if not transcript:
                return VoiceTranscriptionResult(
                    success=False,
                    detected_language=detected_lang,
                    language_probability=round(prob, 3),
                    duration_seconds=round(float(duration), 2) if duration is not None else None,
                    model_name=self.model_size,
                    error="No speech could be recognized in the recording. Please try again or type your message.",
                )

            return VoiceTranscriptionResult(
                success=True,
                text=transcript,
                detected_language=detected_lang,
                language_probability=round(prob, 3),
                duration_seconds=round(float(duration), 2) if duration is not None else None,
                model_name=self.model_size,
            )
        except Exception as exc:
            logger.exception("Whisper transcription failed: %s", exc)
            return VoiceTranscriptionResult(
                success=False,
                model_name=self.model_size,
                error=f"Transcription failed: {exc}",
            )
        finally:
            self._transcribe_semaphore.release()

    def _build_voice_prompt(
        self,
        transcript: str,
        target_lang: Literal["en", "te"],
        history: list[dict[str, str]],
        user_name: str,
    ) -> str:
        recent = history[-4:]
        hist_text = "\n".join(
            f"{m.get('role', 'user')}: {str(m.get('content', ''))[:240]}" for m in recent
        )
        return (
            f"User: {user_name} | Response language: {target_lang}\n"
            + (f"Recent voice turns:\n{hist_text}\n\n" if hist_text else "")
            + f"User said: {transcript}"
        )

    def _resolve_target_lang(self, transcript: str, requested_language: str) -> Literal["en", "te"]:
        req = (requested_language or "auto").strip().lower()
        if req == "te" or _has_telugu_script(transcript):
            return "te"
        return "en"

    async def generate_voice_reply_async(
        self,
        transcript: str,
        language: str = "auto",
        history: Optional[list[dict[str, str]]] = None,
        user_name: str = "Friend",
    ) -> dict[str, Any]:
        """Fast single-call voice AI response without chat orchestrator overhead."""
        t0 = time.perf_counter()
        target_lang = self._resolve_target_lang(transcript, language)

        if not self.llm_client.is_configured():
            msg = (
                "జెమిని AI కీ ఇంకా సెట్ చేయలేదు. దయచేసి backend/.env లో GEMINI_API_KEY జోడించండి."
                if target_lang == "te"
                else "Gemini AI is not configured. Please set GEMINI_API_KEY in backend/.env."
            )
            return {
                "reply": msg,
                "response_language": target_lang,
                "ai_configured": False,
                "latency_ms": round((time.perf_counter() - t0) * 1000),
                "error": "GEMINI_API_KEY missing.",
            }

        prompt = self._build_voice_prompt(transcript, target_lang, history or [], user_name)
        try:
            if hasattr(self.llm_client, "generate_text_async"):
                reply = await self.llm_client.generate_text_async(
                    system_prompt=VOICE_ASSISTANT_PROMPT,
                    user_prompt=prompt,
                    temperature=0.35,
                    max_output_tokens=300,
                    timeout_sec=20.0,
                )
            else:
                reply = self.llm_client.generate_text(
                    system_prompt=VOICE_ASSISTANT_PROMPT,
                    user_prompt=prompt,
                    temperature=0.35,
                )
            latency_ms = round((time.perf_counter() - t0) * 1000)
            logger.info("VoiceAgent reply generated in %d ms (lang=%s)", latency_ms, target_lang)
            return {
                "reply": reply,
                "response_language": target_lang,
                "ai_configured": True,
                "latency_ms": latency_ms,
                "error": None,
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000)
            logger.warning("VoiceAgent LLM call failed (%d ms): %s", latency_ms, exc)
            fallback = (
                f"వాయిస్ సమాధానం పొందడంలో సమస్య వచ్చింది: {exc}"
                if target_lang == "te"
                else f"Could not generate a voice reply right now: {exc}"
            )
            return {
                "reply": fallback,
                "response_language": target_lang,
                "ai_configured": True,
                "latency_ms": latency_ms,
                "error": str(exc),
            }

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        return SpecialistAgentOutput(
            agent="voice",
            success=True,
            message=(
                "SAATHI AI has a dedicated Voice Assistant page supporting English and Telugu speech-to-text "
                "and browser text-to-speech."
            ),
            actions=[],
        )
