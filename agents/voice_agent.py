"""Multilingual Voice Agent using faster-whisper (Whisper Small, CPU INT8)."""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any, Optional

from agents.schemas.agent_schemas import SpecialistAgentOutput, VoiceTranscriptionResult

logger = logging.getLogger("saathi.agents.voice")

ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".ogg", ".m4a", ".mp4", ".flac"}
MAX_AUDIO_BYTES = 15 * 1024 * 1024  # 15 MB
SUPPORTED_LANGUAGES = {"en", "te"}


class VoiceAgent:
    """Speech-to-text agent powered by faster-whisper loaded once in memory (CPU INT8)."""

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
    ):
        self.model_size = (model_size or os.getenv("WHISPER_MODEL", "small")).strip()
        self.device = (device or os.getenv("WHISPER_DEVICE", "cpu")).strip()
        self.compute_type = (compute_type or os.getenv("WHISPER_COMPUTE_TYPE", "int8")).strip()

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
        # Never force English for Telugu audio: only pass language if explicitly selected ('en' or 'te').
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

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        return SpecialistAgentOutput(
            agent="voice",
            success=True,
            message=(
                "SAATHI AI supports English and Telugu speech-to-text via faster-whisper (Small, CPU INT8) "
                "and browser Web Speech text-to-speech when compatible device voices are available. "
                "You can use the microphone button in AI Companion Chat or type your message anytime."
            ),
            actions=[],
        )
