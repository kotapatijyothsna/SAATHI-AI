"""Health & Smart Reminder Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import HEALTH_REMINDER_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.health_reminder")

# Guardrail patterns for medical diagnosis/prescription/dosage change requests
UNSAFE_MEDICAL_PATTERNS = [
    r"\bdiagnos(e|is)\b",
    r"\bprescrib(e|ing)\b",
    r"\bwhat\s+(medicine|medication|drug|pill|tablet|antibiotic)\s+(should|can)\s+i\s+take\b",
    r"\bwhich\s+(medicine|medication|drug|pill|tablet)\s+(should|can)\s+i\s+take\b",
    r"\bshould\s+i\s+(increase|decrease|double|skip|stop|change)\s+my\s+(dose|dosage|medication|medicine)\b",
    r"\bhow\s+much\s+(medicine|medication|mg|dosage)\s+should\s+i\s+take\b",
]


class HealthReminderActionPayload(BaseModel):
    action_type: Literal["create_reminder", "complete_reminder", "list_reminders"]
    title: Optional[str] = None
    description: Optional[str] = None
    category: Literal["general", "medication", "appointment", "water"] = "general"
    remind_at: Optional[str] = None
    is_recurring: bool = False
    recurrence_pattern: Optional[Literal["daily", "weekly", "hourly"]] = None
    reminder_id: Optional[int] = None
    title_match: Optional[str] = None
    status: Optional[Literal["upcoming", "all", "completed"]] = "upcoming"


class HealthReminderLLMResponse(BaseModel):
    safety_refusal: bool = False
    safety_notice: Optional[str] = None
    message: str
    actions: list[HealthReminderActionPayload] = Field(default_factory=list)


class HealthReminderAgent:
    """Specialized agent for smart, health, medication, appointment, and water reminders."""

    name = "health_reminder"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    @staticmethod
    def _is_unsafe_medical_request(text: str) -> bool:
        lowered = text.lower()
        return any(re.search(pattern, lowered) for pattern in UNSAFE_MEDICAL_PATTERNS)

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        if self._is_unsafe_medical_request(instruction):
            notice = (
                "Safety Notice: SAATHI AI cannot diagnose symptoms, prescribe medication, "
                "or advise changing medication dosages. Please consult a licensed doctor or pharmacist."
            )
            return SpecialistAgentOutput(
                agent="health_reminder",
                success=True,
                message=(
                    "I cannot diagnose medical conditions, recommend medications, or adjust dosages. "
                    "Please speak with a qualified healthcare professional for medical advice. "
                    "If you already have a doctor-prescribed schedule, share the exact reminder time and name "
                    "and I will gladly set that reminder for you."
                ),
                actions=[],
                safety_notice=notice,
            )

        try:
            prompt = (
                f"Current local datetime: {context.get('current_datetime', 'unknown')}\n"
                f"Timezone: {context.get('timezone', 'Asia/Kolkata')}\n"
                f"Existing reminders: {json.dumps(context.get('reminders', []), default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=HEALTH_REMINDER_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=HealthReminderLLMResponse,
                temperature=0.1,
            )

            if llm_out.safety_refusal:
                return SpecialistAgentOutput(
                    agent="health_reminder",
                    success=True,
                    message=llm_out.message,
                    actions=[],
                    safety_notice=llm_out.safety_notice
                    or "Medical advice, diagnosis, and dosage changes are outside SAATHI AI's scope.",
                )

            actions: list[AgentAction] = []
            for item in llm_out.actions:
                if item.action_type == "create_reminder" and item.title and item.remind_at:
                    actions.append(
                        AgentAction(
                            action_type="create_reminder",
                            agent="health_reminder",
                            payload={
                                "title": item.title.strip(),
                                "description": item.description,
                                "category": item.category,
                                "remind_at": item.remind_at,
                                "is_recurring": item.is_recurring,
                                "recurrence_pattern": item.recurrence_pattern,
                            },
                            summary=f"Create {item.category} reminder '{item.title.strip()}' at {item.remind_at}",
                        )
                    )
                elif item.action_type == "complete_reminder":
                    actions.append(
                        AgentAction(
                            action_type="complete_reminder",
                            agent="health_reminder",
                            payload={
                                "reminder_id": item.reminder_id,
                                "title_match": (item.title_match or item.title or "").strip(),
                            },
                            summary=f"Complete reminder: {item.title_match or item.title or item.reminder_id}",
                        )
                    )
                elif item.action_type == "list_reminders":
                    actions.append(
                        AgentAction(
                            action_type="list_reminders",
                            agent="health_reminder",
                            payload={"status": item.status or "upcoming"},
                            summary="List reminders",
                        )
                    )

            return SpecialistAgentOutput(
                agent="health_reminder",
                success=True,
                message=llm_out.message,
                actions=actions,
                safety_notice=llm_out.safety_notice,
            )
        except Exception as exc:
            logger.exception("HealthReminderAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="health_reminder",
                success=False,
                message="I ran into an issue while handling your reminder request.",
                error=str(exc),
            )
