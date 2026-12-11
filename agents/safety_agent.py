"""Safety Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import SAFETY_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.safety")

EMERGENCY_ASSUMPTION_PATTERNS = [
    r"\bcall\s+(911|108|112|police|ambulance|emergency\s+services)\s+automatically\b",
    r"\bdetect\s+(a\s+)?(fall|accident|heart\s+attack)\b",
]


class SafetyActionPayload(BaseModel):
    action_type: Literal[
        "create_safety_checkin",
        "confirm_safety_checkin",
        "list_safety_checkins",
        "add_trusted_contact",
    ]
    label: Optional[str] = "Daily Check-in"
    scheduled_at: Optional[str] = None
    grace_period_minutes: int = 30
    is_test_mode: bool = False
    notes: Optional[str] = None
    checkin_id: Optional[int] = None
    name: Optional[str] = None
    relationship_label: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    notify_consent: bool = False
    is_primary: bool = False


class SafetyLLMResponse(BaseModel):
    message: str
    safety_notice: Optional[str] = None
    actions: list[SafetyActionPayload] = Field(default_factory=list)


class SafetyAgent:
    """Specialized agent for consent-based safety check-ins and trusted contacts."""

    name = "safety"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    @staticmethod
    def _requests_unsupported_emergency_automation(text: str) -> bool:
        lowered = text.lower()
        return any(re.search(pat, lowered) for pat in EMERGENCY_ASSUMPTION_PATTERNS)

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        if self._requests_unsupported_emergency_automation(instruction):
            return SpecialistAgentOutput(
                agent="safety",
                success=True,
                message=(
                    "SAATHI AI cannot automatically contact emergency services (such as 112/108/911) "
                    "or detect falls/accidents without dedicated hardware. If you are in an urgent emergency, "
                    "please call local emergency services directly. I can, however, set up consent-based "
                    "scheduled check-ins or a test-mode drill with your trusted contacts."
                ),
                actions=[],
                safety_notice=(
                    "Safety Policy: Missed check-ins do not prove an emergency, and contacts are notified "
                    "only with explicit user consent."
                ),
            )

        try:
            prompt = (
                f"Current local datetime: {context.get('current_datetime', 'unknown')}\n"
                f"Timezone: {context.get('timezone', 'Asia/Kolkata')}\n"
                f"Existing check-ins: {json.dumps(context.get('safety_checkins', []), default=str)}\n"
                f"Trusted contacts: {json.dumps(context.get('trusted_contacts', []), default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=SAFETY_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=SafetyLLMResponse,
                temperature=0.1,
            )

            actions: list[AgentAction] = []
            for item in llm_out.actions:
                if item.action_type == "create_safety_checkin" and item.scheduled_at:
                    actions.append(
                        AgentAction(
                            action_type="create_safety_checkin",
                            agent="safety",
                            payload={
                                "label": (item.label or "Daily Check-in").strip(),
                                "scheduled_at": item.scheduled_at,
                                "grace_period_minutes": max(1, min(item.grace_period_minutes, 1440)),
                                "is_test_mode": bool(item.is_test_mode),
                                "notes": item.notes,
                            },
                            summary=f"Schedule {'TEST MODE ' if item.is_test_mode else ''}safety check-in '{item.label}'",
                        )
                    )
                elif item.action_type == "confirm_safety_checkin":
                    actions.append(
                        AgentAction(
                            action_type="confirm_safety_checkin",
                            agent="safety",
                            payload={"checkin_id": item.checkin_id},
                            summary="Confirm safety check-in status",
                        )
                    )
                elif item.action_type == "list_safety_checkins":
                    actions.append(
                        AgentAction(
                            action_type="list_safety_checkins",
                            agent="safety",
                            payload={},
                            summary="List safety check-ins",
                        )
                    )
                elif item.action_type == "add_trusted_contact" and item.name:
                    actions.append(
                        AgentAction(
                            action_type="add_trusted_contact",
                            agent="safety",
                            payload={
                                "name": item.name.strip(),
                                "relationship_label": item.relationship_label,
                                "phone": item.phone,
                                "email": item.email,
                                "notify_consent": bool(item.notify_consent),
                                "is_primary": bool(item.is_primary),
                            },
                            summary=f"Add trusted contact '{item.name.strip()}'",
                        )
                    )

            return SpecialistAgentOutput(
                agent="safety",
                success=True,
                message=llm_out.message,
                actions=actions,
                safety_notice=llm_out.safety_notice,
            )
        except Exception as exc:
            logger.exception("SafetyAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="safety",
                success=False,
                message="I ran into an issue while processing your safety check-in request.",
                error=str(exc),
            )
