"""Social Connection Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import SOCIAL_CONNECTION_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.social")


class SocialActionPayload(BaseModel):
    action_type: Literal["create_social_reminder", "list_social_reminders"]
    contact_name: Optional[str] = None
    occasion_type: Literal["birthday", "call", "occasion"] = "call"
    title: Optional[str] = None
    event_date: Optional[str] = None
    is_recurring_yearly: bool = False
    notes: Optional[str] = None


class SocialLLMResponse(BaseModel):
    message: str
    actions: list[SocialActionPayload] = Field(default_factory=list)


class SocialConnectionAgent:
    """Specialized agent for family calls, birthdays, important dates, and social wellbeing."""

    name = "social_connection"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        try:
            prompt = (
                f"Current local date: {context.get('current_date', 'unknown')}\n"
                f"Trusted contacts: {json.dumps(context.get('trusted_contacts', []), default=str)}\n"
                f"Existing social reminders: {json.dumps(context.get('social_reminders', []), default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=SOCIAL_CONNECTION_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=SocialLLMResponse,
                temperature=0.25,
            )

            actions: list[AgentAction] = []
            for item in llm_out.actions:
                if item.action_type == "create_social_reminder" and item.contact_name and item.title and item.event_date:
                    actions.append(
                        AgentAction(
                            action_type="create_social_reminder",
                            agent="social_connection",
                            payload={
                                "contact_name": item.contact_name.strip(),
                                "occasion_type": item.occasion_type,
                                "title": item.title.strip(),
                                "event_date": item.event_date,
                                "is_recurring_yearly": bool(
                                    item.is_recurring_yearly or item.occasion_type == "birthday"
                                ),
                                "notes": item.notes,
                            },
                            summary=f"Create {item.occasion_type} reminder '{item.title.strip()}' on {item.event_date}",
                        )
                    )
                elif item.action_type == "list_social_reminders":
                    actions.append(
                        AgentAction(
                            action_type="list_social_reminders",
                            agent="social_connection",
                            payload={},
                            summary="List social reminders",
                        )
                    )

            return SpecialistAgentOutput(
                agent="social_connection",
                success=True,
                message=llm_out.message,
                actions=actions,
            )
        except Exception as exc:
            logger.exception("SocialConnectionAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="social_connection",
                success=False,
                message="I ran into an issue while handling your social connection request.",
                error=str(exc),
            )
