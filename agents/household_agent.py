"""Household Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from agents.prompts.system_prompts import HOUSEHOLD_AGENT_PROMPT
from agents.schemas.agent_schemas import AgentAction, SpecialistAgentOutput
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client

logger = logging.getLogger("saathi.agents.household")


class HouseholdActionPayload(BaseModel):
    action_type: Literal[
        "add_shopping_item",
        "remove_shopping_item",
        "toggle_shopping_item",
        "create_household_task",
        "complete_household_task",
        "list_household",
    ]
    name: Optional[str] = None
    quantity: Optional[str] = None
    category: Optional[str] = None
    item_id: Optional[int] = None
    name_match: Optional[str] = None
    purchased: Optional[bool] = None
    title: Optional[str] = None
    due_date: Optional[str] = None
    is_recurring: bool = False
    recurrence_pattern: Optional[Literal["daily", "weekly", "monthly"]] = None
    notes: Optional[str] = None
    task_id: Optional[int] = None
    title_match: Optional[str] = None
    scope: Optional[Literal["all", "shopping", "tasks"]] = "all"


class HouseholdLLMResponse(BaseModel):
    message: str
    actions: list[HouseholdActionPayload] = Field(default_factory=list)


class HouseholdAgent:
    """Specialized agent for shopping lists, groceries, chores, cleaning, and bills."""

    name = "household"

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client

    def handle(self, instruction: str, context: dict[str, Any]) -> SpecialistAgentOutput:
        try:
            prompt = (
                f"Current local date: {context.get('current_date', 'unknown')}\n"
                f"Current shopping list: {json.dumps(context.get('shopping_items', []), default=str)}\n"
                f"Current household tasks: {json.dumps(context.get('household_tasks', []), default=str)}\n\n"
                f"User / Orchestrator instruction: {instruction}"
            )
            llm_out = self.client.generate_structured(
                system_prompt=HOUSEHOLD_AGENT_PROMPT,
                user_prompt=prompt,
                response_schema=HouseholdLLMResponse,
                temperature=0.2,
            )

            actions: list[AgentAction] = []
            for item in llm_out.actions:
                if item.action_type == "add_shopping_item" and item.name:
                    actions.append(
                        AgentAction(
                            action_type="add_shopping_item",
                            agent="household",
                            payload={
                                "name": item.name.strip(),
                                "quantity": item.quantity or "1",
                                "category": item.category or "groceries",
                            },
                            summary=f"Add '{item.name.strip()}' to shopping list",
                        )
                    )
                elif item.action_type == "remove_shopping_item":
                    actions.append(
                        AgentAction(
                            action_type="remove_shopping_item",
                            agent="household",
                            payload={
                                "item_id": item.item_id,
                                "name_match": (item.name_match or item.name or "").strip(),
                            },
                            summary=f"Remove '{item.name_match or item.name or item.item_id}' from shopping list",
                        )
                    )
                elif item.action_type == "toggle_shopping_item":
                    actions.append(
                        AgentAction(
                            action_type="toggle_shopping_item",
                            agent="household",
                            payload={
                                "item_id": item.item_id,
                                "name_match": (item.name_match or item.name or "").strip(),
                                "purchased": True if item.purchased is None else item.purchased,
                            },
                            summary=f"Update shopping item '{item.name_match or item.name or item.item_id}'",
                        )
                    )
                elif item.action_type == "create_household_task" and item.title:
                    cat = item.category if item.category in ("chore", "cleaning", "bill", "grocery", "maintenance") else "chore"
                    actions.append(
                        AgentAction(
                            action_type="create_household_task",
                            agent="household",
                            payload={
                                "title": item.title.strip(),
                                "category": cat,
                                "due_date": item.due_date,
                                "is_recurring": item.is_recurring,
                                "recurrence_pattern": item.recurrence_pattern,
                                "notes": item.notes,
                            },
                            summary=f"Create household {cat}: {item.title.strip()}",
                        )
                    )
                elif item.action_type == "complete_household_task":
                    actions.append(
                        AgentAction(
                            action_type="complete_household_task",
                            agent="household",
                            payload={
                                "task_id": item.task_id,
                                "title_match": (item.title_match or item.title or "").strip(),
                            },
                            summary=f"Complete household task: {item.title_match or item.title or item.task_id}",
                        )
                    )
                elif item.action_type == "list_household":
                    actions.append(
                        AgentAction(
                            action_type="list_household",
                            agent="household",
                            payload={"scope": item.scope or "all"},
                            summary="List household tasks and shopping items",
                        )
                    )

            return SpecialistAgentOutput(
                agent="household",
                success=True,
                message=llm_out.message,
                actions=actions,
            )
        except Exception as exc:
            logger.exception("HouseholdAgent error: %s", exc)
            return SpecialistAgentOutput(
                agent="household",
                success=False,
                message="I ran into an issue while handling your household request.",
                error=str(exc),
            )
