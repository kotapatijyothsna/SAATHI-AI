"""Consent-based Personal Memory Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import MEMORY_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.memory")

SENSITIVE_KEYWORDS = ("password", "passcode", "pin", "cvv", "aadhaar", "ssn", "credit card", "bank account")


class MemoryActionPayload(BaseModel):
    action_type: Literal["save_memory", "delete_memory", "list_memories"]
    category: Literal["preference", "language", "routine", "household", "social"] = "preference"
    key: Optional[str] = None
    value: Optional[str] = None
    memory_id: Optional[int] = None
    key_match: Optional[str] = None


class MemoryLLMResponse(BaseModel):
    message: str
    actions: list[MemoryActionPayload] = Field(default_factory=list)


class MemoryAgent:
    """Consent-based personal memory agent that supplies and manages user-approved preferences."""

    name = "memory"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    @staticmethod
    def get_approved_preferences(memories: list[dict[str, Any]], consent_enabled: bool) -> list[dict[str, Any]]:
        if not consent_enabled:
            return []
        return [m for m in memories if m.get("user_approved", False)]

    @staticmethod
    def _contains_sensitive_secret(key: str, value: str) -> bool:
        combined = f"{key} {value}".lower()
        return any(kw in combined for kw in SENSITIVE_KEYWORDS)

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        consent_enabled = bool(context.get("memory_consent", False))
        existing_memories = context.get("memories", [])

        try:
            prompt = (
                f"Memory consent enabled: {consent_enabled}\n"
                f"Existing memories: {json.dumps(existing_memories, default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=MEMORY_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=MemoryLLMResponse,
                temperature=0.1,
            )

            actions: list[AgentAction] = []
            blocked_for_consent = False
            blocked_for_privacy = False

            for item in llm_out.actions:
                if item.action_type == "save_memory" and item.key and item.value:
                    if not consent_enabled:
                        blocked_for_consent = True
                        continue
                    if self._contains_sensitive_secret(item.key, item.value):
                        blocked_for_privacy = True
                        continue
                    actions.append(
                        AgentAction(
                            action_type="save_memory",
                            agent="memory",
                            payload={
                                "category": item.category,
                                "key": item.key.strip(),
                                "value": item.value.strip(),
                            },
                            summary=f"Save approved preference '{item.key.strip()}'",
                        )
                    )
                elif item.action_type == "delete_memory":
                    actions.append(
                        AgentAction(
                            action_type="delete_memory",
                            agent="memory",
                            payload={
                                "memory_id": item.memory_id,
                                "key_match": (item.key_match or item.key or "").strip(),
                            },
                            summary=f"Delete memory '{item.key_match or item.key or item.memory_id}'",
                        )
                    )
                elif item.action_type == "list_memories":
                    actions.append(
                        AgentAction(
                            action_type="list_memories",
                            agent="memory",
                            payload={},
                            summary="List saved memories",
                        )
                    )

            msg = llm_out.message
            if blocked_for_consent:
                msg = (
                    "Personal Memory consent is currently turned OFF for your account, so I did not store "
                    "that preference. You can enable Personal Memory anytime on the Memory or Settings page."
                )
            elif blocked_for_privacy:
                msg = (
                    "For your security, SAATHI AI does not store passwords, PINs, card numbers, "
                    "or sensitive identity numbers in personal memory."
                )

            return SpecialistAgentOutput(
                agent="memory",
                success=True,
                message=msg,
                actions=actions,
            )
        except Exception as exc:
            logger.exception("MemoryAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="memory",
                success=False,
                message="I ran into an issue while managing personal memory.",
                error=str(exc),
            )
