"""Routine Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import ROUTINE_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.routine")


class RoutineActionPayload(BaseModel):
    action_type: Literal["create_routine_task", "complete_routine_task", "list_routine_tasks"]
    title: Optional[str] = None
    routine_type: Optional[Literal["morning", "evening", "daily", "all"]] = "daily"
    scheduled_time: Optional[str] = None
    description: Optional[str] = None
    is_recurring: bool = True
    task_id: Optional[int] = None
    title_match: Optional[str] = None


class RoutineLLMResponse(BaseModel):
    message: str
    actions: list[RoutineActionPayload] = Field(default_factory=list)


class RoutineAgent:
    """Specialized agent managing morning, evening, and daily routines."""

    name = "routine"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        try:
            prompt = (
                f"Current local datetime: {context.get('current_datetime', 'unknown')}\n"
                f"Existing routine tasks: {json.dumps(context.get('routine_tasks', []), default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=ROUTINE_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=RoutineLLMResponse,
                temperature=0.2,
            )

            actions: list[AgentAction] = []
            for item in llm_out.actions:
                if item.action_type == "create_routine_task" and item.title:
                    rtype = item.routine_type if item.routine_type in ("morning", "evening", "daily") else "daily"
                    actions.append(
                        AgentAction(
                            action_type="create_routine_task",
                            agent="routine",
                            payload={
                                "title": item.title.strip(),
                                "routine_type": rtype,
                                "scheduled_time": item.scheduled_time,
                                "description": item.description,
                                "is_recurring": item.is_recurring,
                            },
                            summary=f"Create {rtype} routine task: {item.title.strip()}",
                        )
                    )
                elif item.action_type == "complete_routine_task":
                    actions.append(
                        AgentAction(
                            action_type="complete_routine_task",
                            agent="routine",
                            payload={
                                "task_id": item.task_id,
                                "title_match": (item.title_match or item.title or "").strip(),
                            },
                            summary=f"Complete routine task: {item.title_match or item.title or item.task_id}",
                        )
                    )
                elif item.action_type == "list_routine_tasks":
                    actions.append(
                        AgentAction(
                            action_type="list_routine_tasks",
                            agent="routine",
                            payload={"routine_type": item.routine_type or "all"},
                            summary="List routine tasks",
                        )
                    )

            return SpecialistAgentOutput(
                agent="routine",
                success=True,
                message=llm_out.message,
                actions=actions,
            )
        except Exception as exc:
            logger.exception("RoutineAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="routine",
                success=False,
                message="I ran into an issue while processing your routine request.",
                error=str(exc),
            )
