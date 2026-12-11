"""Google Gen AI (`google-genai`) wrapper for SAATHI AI agents."""

from __future__ import annotations

import json
import logging
import os
from typing import Optional, Type, TypeVar

from pydantic import BaseModel

logger = logging.getLogger("saathi.gemini")

T = TypeVar("T", bound=BaseModel)

# Ordered preference from newest active text-generation models to older fallbacks.
PREFERRED_MODEL_CANDIDATES = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-flash-latest",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "gemini-pro-latest",
)

EXCLUDED_MODEL_SUBSTRINGS = (
    "-tts",
    "-image",
    "-audio",
    "transcribe",
    "robotics",
    "computer-use",
    "embedding",
    "-live",
    "nano-banana",
    "decision",
)


class GeminiConfigurationError(RuntimeError):
    """Raised when Gemini API is not configured or unavailable."""


class GeminiClientWrapper:
    """Thin, safe wrapper around the official `google-genai` SDK."""

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        self._api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self._configured_model = (model_name if model_name is not None else os.getenv("GEMINI_MODEL", "auto")).strip()
        self._client = None
        self._resolved_model: Optional[str] = None
        self._candidate_queue: list[str] = []

    def refresh_config(self, api_key: Optional[str] = None, model_name: Optional[str] = None) -> None:
        if api_key is not None:
            self._api_key = api_key.strip()
        if model_name is not None:
            self._configured_model = model_name.strip()
        self._client = None
        self._resolved_model = None
        self._candidate_queue = []

    def is_configured(self) -> bool:
        key = self._api_key or os.getenv("GEMINI_API_KEY", "").strip()
        return bool(key) and key != "your_gemini_api_key"

    def _get_client(self):
        if not self.is_configured():
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is missing or still set to the placeholder value. "
                "Add a valid key from Google AI Studio (https://aistudio.google.com/apikey) to backend/.env."
            )
        if self._client is None:
            from google import genai  # Official google-genai SDK

            key = self._api_key or os.getenv("GEMINI_API_KEY", "").strip()
            self._client = genai.Client(api_key=key)
        return self._client

    def _build_candidate_models(self) -> list[str]:
        if self._candidate_queue:
            return self._candidate_queue

        configured = self._configured_model or os.getenv("GEMINI_MODEL", "auto").strip()
        if configured and configured.lower() != "auto":
            self._candidate_queue = [configured]
            return self._candidate_queue

        client = self._get_client()
        available_names: list[str] = []
        try:
            for model in client.models.list():
                name = getattr(model, "name", "") or ""
                if name.startswith("models/"):
                    name = name[len("models/"):]
                lowered = name.lower()
                supported_actions = getattr(model, "supported_actions", None) or []
                if supported_actions and "generateContent" not in supported_actions:
                    continue
                if "gemini" in lowered and not any(bad in lowered for bad in EXCLUDED_MODEL_SUBSTRINGS):
                    available_names.append(name)
        except Exception as exc:
            logger.warning("Could not list Gemini models dynamically (%s); using default list.", exc)
            self._candidate_queue = list(PREFERRED_MODEL_CANDIDATES)
            return self._candidate_queue

        ordered: list[str] = []
        for pref in PREFERRED_MODEL_CANDIDATES:
            if pref in available_names and pref not in ordered:
                ordered.append(pref)
        for name in available_names:
            if name not in ordered:
                ordered.append(name)

        self._candidate_queue = ordered or list(PREFERRED_MODEL_CANDIDATES)
        return self._candidate_queue

    def resolve_model(self) -> str:
        """Resolve a supported Gemini model available to the configured API key."""
        if self._resolved_model:
            return self._resolved_model
        candidates = self._build_candidate_models()
        self._resolved_model = candidates[0]
        logger.info("Selected Gemini model: %s", self._resolved_model)
        return self._resolved_model

    def _call_with_model_fallback(self, invoke_fn):
        candidates = self._build_candidate_models()
        if self._resolved_model and self._resolved_model in candidates:
            ordered = [self._resolved_model, *[c for c in candidates if c != self._resolved_model]]
        else:
            ordered = candidates

        last_exc = None
        for model_name in ordered[:6]:
            try:
                result = invoke_fn(model_name)
                if self._resolved_model != model_name:
                    self._resolved_model = model_name
                    logger.info("Active Gemini model verified: %s", model_name)
                return result
            except Exception as exc:
                err_str = str(exc)
                if "404" in err_str or "NOT_FOUND" in err_str or "no longer available" in err_str.lower() or "400" in err_str and "modalities" in err_str.lower():
                    logger.warning("Model %s unavailable for this key (%s); trying next candidate.", model_name, err_str[:120])
                    last_exc = exc
                    continue
                raise
        raise last_exc or RuntimeError("No supported Gemini text model succeeded for this API key.")

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
    ) -> T:
        """Generate a validated Pydantic object using Gemini structured outputs."""
        from google.genai import types

        client = self._get_client()

        def _invoke(model_name: str):
            return client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                ),
            )

        response = self._call_with_model_fallback(_invoke)

        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, response_schema):
            return parsed

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty structured response.")
        data = json.loads(text)
        return response_schema.model_validate(data)

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> str:
        """Generate natural-language text using Gemini."""
        from google.genai import types

        client = self._get_client()

        def _invoke(model_name: str):
            return client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                ),
            )

        response = self._call_with_model_fallback(_invoke)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty text response.")
        return text


gemini_client = GeminiClientWrapper()
