"""Wellbeing & Personal Care Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import WELLBEING_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.wellbeing")


class WellbeingRoutineSuggestion(BaseModel):
    title: str
    routine_type: str = "daily"
    scheduled_time: Optional[str] = None
    description: Optional[str] = None


class WellbeingLLMResponse(BaseModel):
    message: str
    safety_notice: Optional[str] = None
    suggested_activities: list[WellbeingRoutineSuggestion] = Field(default_factory=list)


class WellbeingAgent:
    """Specialized agent for mental wellness, stress management, mood check-ins, and personal care habits."""

    name = "wellbeing"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        try:
            prompt = (
                f"Current local datetime: {context.get('current_datetime', 'unknown')}\n"
                f"User preferences: {json.dumps(context.get('user', {}), default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=WELLBEING_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=WellbeingLLMResponse,
                temperature=0.3,
            )

            actions: list[AgentAction] = []
            for item in llm_out.suggested_activities:
                if item.title.strip():
                    actions.append(
                        AgentAction(
                            action_type="create_routine_task",
                            agent="wellbeing",
                            payload={
                                "title": item.title.strip(),
                                "routine_type": item.routine_type if item.routine_type in ("morning", "evening", "daily") else "daily",
                                "scheduled_time": item.scheduled_time,
                                "description": item.description,
                                "is_recurring": True,
                            },
                            summary=f"Suggest wellness activity: {item.title.strip()}",
                        )
                    )

            return SpecialistAgentOutput(
                agent="wellbeing",
                success=True,
                message=llm_out.message,
                actions=actions,
                safety_notice=llm_out.safety_notice,
            )
        except Exception as exc:
            logger.exception("WellbeingAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="wellbeing",
                success=False,
                message="I ran into an issue while preparing your wellness guidance.",
                error=str(exc),
            )
