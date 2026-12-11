"""High-speed Google Gen AI (`google-genai`) wrapper with caching, async, streaming, and timeouts."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
from typing import AsyncIterator, Optional, Type, TypeVar

from pydantic import BaseModel

logger = logging.getLogger("saathi.gemini")

T = TypeVar("T", bound=BaseModel)

# Ordered by lowest latency first so interactive responses avoid slow thinking models.
PREFERRED_MODEL_CANDIDATES = (
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3-flash-preview",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash",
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

DEFAULT_TIMEOUT_MS = 25000


class GeminiConfigurationError(RuntimeError):
    """Raised when Gemini API is not configured or unavailable."""


def _is_fallback_model_error(err_str: str) -> bool:
    lowered = err_str.lower()
    return (
        "404" in err_str
        or "NOT_FOUND" in err_str
        or "no longer available" in lowered
        or ("400" in err_str and "modalities" in lowered)
        or "503" in err_str
        or "UNAVAILABLE" in err_str
    )


class GeminiClientWrapper:
    """Reusable singleton-friendly wrapper around the official `google-genai` SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
    ):
        self._api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self._configured_model = (model_name if model_name is not None else os.getenv("GEMINI_MODEL", "auto")).strip()
        self._timeout_ms = timeout_ms
        self._client = None
        self._resolved_model: Optional[str] = None
        self._candidate_queue: list[str] = []
        self._lock = threading.Lock()

    def refresh_config(self, api_key: Optional[str] = None, model_name: Optional[str] = None) -> None:
        """Only invalidate cached client & model resolution when configuration actually changes."""
        next_key = (api_key if api_key is not None else self._api_key).strip()
        next_model = (model_name if model_name is not None else self._configured_model).strip()
        if next_key == self._api_key and next_model == self._configured_model:
            return
        with self._lock:
            if next_key == self._api_key and next_model == self._configured_model:
                return
            self._api_key = next_key
            self._configured_model = next_model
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
        if self._client is not None:
            return self._client

        with self._lock:
            if self._client is None:
                from google import genai
                from google.genai import types

                key = self._api_key or os.getenv("GEMINI_API_KEY", "").strip()
                self._client = genai.Client(
                    api_key=key,
                    http_options=types.HttpOptions(timeout=self._timeout_ms),
                )
        return self._client

    def _build_candidate_models(self) -> list[str]:
        if self._candidate_queue:
            return self._candidate_queue

        configured = self._configured_model or os.getenv("GEMINI_MODEL", "auto").strip()
        if configured and configured.lower() != "auto":
            self._candidate_queue = [configured]
            return self._candidate_queue

        with self._lock:
            if self._candidate_queue:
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
                logger.warning("Could not list Gemini models dynamically (%s); using ordered fast defaults.", exc)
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
        """Resolve and cache the fastest supported Gemini model for the configured key."""
        if self._resolved_model:
            return self._resolved_model
        candidates = self._build_candidate_models()
        self._resolved_model = candidates[0]
        logger.info("Selected Gemini model: %s", self._resolved_model)
        return self._resolved_model

    def _ordered_candidates(self) -> list[str]:
        candidates = self._build_candidate_models()
        if self._resolved_model and self._resolved_model in candidates:
            return [self._resolved_model, *[c for c in candidates if c != self._resolved_model]]
        return candidates

    def _call_with_model_fallback(self, invoke_fn):
        ordered = self._ordered_candidates()
        last_exc = None
        for model_name in ordered[:6]:
            t0 = time.perf_counter()
            try:
                result = invoke_fn(model_name)
                elapsed_ms = (time.perf_counter() - t0) * 1000
                if self._resolved_model != model_name:
                    self._resolved_model = model_name
                    logger.info("Active Gemini model cached: %s", model_name)
                logger.info("Gemini sync call model=%s duration_ms=%.1f", model_name, elapsed_ms)
                return result
            except Exception as exc:
                if _is_fallback_model_error(str(exc)):
                    logger.warning("Model %s unavailable (%s); trying next.", model_name, str(exc)[:120])
                    last_exc = exc
                    continue
                raise
        raise last_exc or RuntimeError("No supported Gemini text model succeeded for this API key.")

    async def _call_async_with_model_fallback(self, invoke_coro_fn, timeout_sec: float = 25.0):
        ordered = self._ordered_candidates()
        last_exc = None
        for model_name in ordered[:6]:
            t0 = time.perf_counter()
            try:
                result = await asyncio.wait_for(invoke_coro_fn(model_name), timeout=timeout_sec)
                elapsed_ms = (time.perf_counter() - t0) * 1000
                if self._resolved_model != model_name:
                    self._resolved_model = model_name
                    logger.info("Active Gemini model cached: %s", model_name)
                logger.info("Gemini async call model=%s duration_ms=%.1f", model_name, elapsed_ms)
                return result
            except asyncio.TimeoutError as exc:
                logger.warning("Gemini async call timed out after %.1fs on model=%s", timeout_sec, model_name)
                raise TimeoutError(f"AI service timed out after {int(timeout_sec)} seconds.") from exc
            except Exception as exc:
                if _is_fallback_model_error(str(exc)):
                    logger.warning("Model %s unavailable (%s); trying next.", model_name, str(exc)[:120])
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
        return response_schema.model_validate(json.loads(text))

    async def generate_structured_async(
        self,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[T],
        temperature: float = 0.2,
        timeout_sec: float = 22.0,
    ) -> T:
        from google.genai import types

        client = self._get_client()

        async def _invoke(model_name: str):
            return await client.aio.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                ),
            )

        response = await self._call_async_with_model_fallback(_invoke, timeout_sec=timeout_sec)
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, response_schema):
            return parsed

        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty structured response.")
        return response_schema.model_validate(json.loads(text))

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 600,
    ) -> str:
        from google.genai import types

        client = self._get_client()

        def _invoke(model_name: str):
            return client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                ),
            )

        response = self._call_with_model_fallback(_invoke)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty text response.")
        return text

    async def generate_text_async(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 600,
        timeout_sec: float = 22.0,
    ) -> str:
        from google.genai import types

        client = self._get_client()

        async def _invoke(model_name: str):
            return await client.aio.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                ),
            )

        response = await self._call_async_with_model_fallback(_invoke, timeout_sec=timeout_sec)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty text response.")
        return text

    async def stream_text_async(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 600,
        timeout_sec: float = 25.0,
    ) -> AsyncIterator[str]:
        """Yield progressive response chunks asynchronously from Gemini."""
        from google.genai import types

        client = self._get_client()
        ordered = self._ordered_candidates()
        last_exc = None

        for model_name in ordered[:6]:
            t0 = time.perf_counter()
            ttft_logged = False
            try:
                stream = await asyncio.wait_for(
                    client.aio.models.generate_content_stream(
                        model=model_name,
                        contents=user_prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            temperature=temperature,
                            max_output_tokens=max_output_tokens,
                        ),
                    ),
                    timeout=timeout_sec,
                )
                async for chunk in stream:
                    piece = getattr(chunk, "text", None) or ""
                    if piece:
                        if not ttft_logged:
                            ttft_logged = True
                            logger.info(
                                "Gemini stream TTFT model=%s ttft_ms=%.1f",
                                model_name,
                                (time.perf_counter() - t0) * 1000,
                            )
                        yield piece
                if self._resolved_model != model_name:
                    self._resolved_model = model_name
                logger.info(
                    "Gemini stream completed model=%s total_ms=%.1f",
                    model_name,
                    (time.perf_counter() - t0) * 1000,
                )
                return
            except asyncio.TimeoutError as exc:
                logger.warning("Gemini stream timed out after %.1fs on model=%s", timeout_sec, model_name)
                raise TimeoutError(f"AI streaming timed out after {int(timeout_sec)} seconds.") from exc
            except Exception as exc:
                if _is_fallback_model_error(str(exc)):
                    logger.warning("Stream model %s unavailable (%s); trying next.", model_name, str(exc)[:120])
                    last_exc = exc
                    continue
                raise

        raise last_exc or RuntimeError("No supported Gemini streaming model succeeded.")


gemini_client = GeminiClientWrapper()
