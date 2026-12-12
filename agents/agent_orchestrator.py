"""Central Agent Orchestrator for SAATHI AI."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from agents.health_reminder_agent import HealthReminderAgent
from agents.household_agent import HouseholdAgent
from agents.prompts.system_prompts import (
    CARE_JOURNEY_ADJUST_PROMPT,
    CARE_JOURNEY_PLANNER_PROMPT,
    CARE_JOURNEY_SUMMARY_PROMPT,
)
from agents.routine_agent import RoutineAgent
from agents.safety_agent import SafetyAgent
from agents.schemas.agent_schemas import (
    AgentAction,
    AgentName,
    CareJourneyAdjustmentOutput,
    CareJourneyAIPlan,
    CareJourneySummaryOutput,
    OrchestratorResult,
    SpecialistAgentOutput,
    SubTaskAssignment,
)
from agents.social_connection_agent import SocialConnectionAgent
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client
from agents.voice_agent import VoiceAgent
from agents.wellbeing_agent import WellbeingAgent

logger = logging.getLogger("saathi.orchestrator")

# Base category -> specialist agent routing table
CATEGORY_AGENT_MAP: dict[str, list[AgentName]] = {
    "medical_care": ["health_reminder", "routine"],
    "medication_care": ["health_reminder", "safety"],
    "mental_wellness": ["wellbeing"],
    "daily_living": ["routine", "household"],
    "elderly_care": ["health_reminder", "routine", "safety", "social_connection"],
    "personal_care": ["routine", "wellbeing"],
    "caregiver_support": ["social_connection", "routine"],
}

AGENT_ROLE_DESCRIPTIONS: dict[str, str] = {
    "health_reminder": "Health & Medication Reminder Specialist (appointments, user-entered medicine schedules, hydration)",
    "routine": "Daily Living & Routine Specialist (morning/evening routines, meals, sleep, exercise)",
    "household": "Daily Assistance & Household Specialist (groceries, chores, practical responsibilities)",
    "wellbeing": "Mental Wellness & Personal Care Specialist (mood check-ins, breathing, relaxation, journaling, healthy habits)",
    "safety": "Safety & Check-in Specialist (daily check-ins, missed-medication escalation with user consent)",
    "social_connection": "Family & Caregiver Coordination Specialist (caregiver assignments, family check-ins, updates)",
}


class AgentOrchestrator:
    """Routes tasks from MainAgent and Care Journey requests to specialized agents."""

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client
        self.registry = {
            "routine": RoutineAgent(self.client),
            "health_reminder": HealthReminderAgent(self.client),
            "household": HouseholdAgent(self.client),
            "safety": SafetyAgent(self.client),
            "social_connection": SocialConnectionAgent(self.client),
            "wellbeing": WellbeingAgent(self.client),
            "voice": VoiceAgent(),
        }

    def coordinate(
        self,
        subtasks: list[SubTaskAssignment],
        context: dict[str, Any],
    ) -> OrchestratorResult:
        """Dispatch subtasks to specialized agents and aggregate structured outputs."""
        agents_invoked: list[AgentName] = []
        proposed_actions: list[AgentAction] = []
        agent_outputs: list[SpecialistAgentOutput] = []
        summaries: list[str] = []
        errors: list[str] = []

        for subtask in subtasks:
            agent_key = subtask.agent
            if agent_key in ("main", "general"):
                continue

            agent = self.registry.get(agent_key)
            if agent is None:
                msg = f"Unknown specialized agent requested: {agent_key}"
                logger.warning(msg)
                errors.append(msg)
                continue

            try:
                output = agent.handle(subtask.instruction, context)
                if agent_key not in agents_invoked:
                    agents_invoked.append(agent_key)
                agent_outputs.append(output)

                if output.success:
                    proposed_actions.extend(output.actions)
                    if output.message:
                        summaries.append(output.message)
                    if output.safety_notice:
                        summaries.append(output.safety_notice)
                else:
                    if output.error:
                        errors.append(f"{agent_key}: {output.error}")
                    if output.message:
                        summaries.append(output.message)
            except Exception as exc:
                logger.exception("Orchestrator caught exception in %s: %s", agent_key, exc)
                err = f"{agent_key} failed unexpectedly: {exc}"
                errors.append(err)
                agent_outputs.append(
                    SpecialistAgentOutput(
                        agent=agent_key,
                        success=False,
                        message=f"The {agent_key} agent encountered an unexpected error.",
                        error=str(exc),
                    )
                )

        overall_success = any(out.success for out in agent_outputs) if agent_outputs else len(errors) == 0
        return OrchestratorResult(
            success=overall_success,
            agents_invoked=agents_invoked,
            proposed_actions=proposed_actions,
            agent_outputs=agent_outputs,
            combined_summary="\n\n".join(summaries).strip(),
            errors=errors,
        )

    def select_agents_for_care_journey(self, category_slug: str, description: str) -> list[AgentName]:
        """Select primary + complementary agents based on category and multi-need keywords."""
        selected: list[AgentName] = list(CATEGORY_AGENT_MAP.get(category_slug, ["routine", "health_reminder"]))
        text = (description or "").lower()

        keyword_agents: list[tuple[str, AgentName]] = [
            (r"\b(medicine|medication|tablet|pill|dose|hospital|doctor|appointment|recovery|test)\b", "health_reminder"),
            (r"\b(routine|morning|evening|meal|breakfast|lunch|dinner|sleep|water|walk|exercise)\b", "routine"),
            (r"\b(stress|mood|anxiety|mental|journal|breathe|breathing|relax|mindful|sleep)\b", "wellbeing"),
            (r"\b(family|father|mother|parent|caregiver|son|daughter|update|support)\b", "social_connection"),
            (r"\b(check[- ]?in|missed|escalat|alert|safe)\b", "safety"),
            (r"\b(grocery|groceries|chore|clean|bill|household)\b", "household"),
        ]
        for pattern, agent_name in keyword_agents:
            if re.search(pattern, text) and agent_name not in selected:
                selected.append(agent_name)
        return selected

    def plan_care_journey(
        self,
        category_slug: str,
        category_name: str,
        title: str,
        description: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        reminder_prefs: Optional[dict[str, Any]] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> tuple[CareJourneyAIPlan, list[AgentName]]:
        """Generate a validated AI Care Journey plan via the coordinating Gemini client."""
        agents = self.select_agents_for_care_journey(category_slug, description)
        agent_briefs = "\n".join(
            f"- {a}: {AGENT_ROLE_DESCRIPTIONS.get(a, a)}"
            for a in agents
            if a in self.registry
        )
        ctx = context or {}
        user_prompt = (
            f"Category: {category_name} ({category_slug})\n"
            f"Journey Title: {title}\n"
            f"User Request / Description: {description}\n"
            f"Start Date: {start_date or 'Today'}\n"
            f"End Date: {end_date or 'Ongoing / Not specified'}\n"
            f"Reminder Preferences: {json.dumps(reminder_prefs or {}, default=str)}\n"
            f"User Timezone: {ctx.get('timezone', 'Asia/Kolkata')}\n"
            f"Coordinating Agents:\n{agent_briefs}\n"
        )
        plan = self.client.generate_structured(
            system_prompt=CARE_JOURNEY_PLANNER_PROMPT,
            user_prompt=user_prompt,
            response_schema=CareJourneyAIPlan,
            temperature=0.25,
        )
        return plan, agents

    def summarize_care_journey(
        self,
        journey_snapshot: dict[str, Any],
    ) -> CareJourneySummaryOutput:
        """Generate a grounded progress summary and next-step insights via Gemini."""
        user_prompt = f"Care Journey Snapshot (data only):\n{json.dumps(journey_snapshot, default=str)}"
        return self.client.generate_structured(
            system_prompt=CARE_JOURNEY_SUMMARY_PROMPT,
            user_prompt=user_prompt,
            response_schema=CareJourneySummaryOutput,
            temperature=0.25,
        )

    def adapt_care_journey_from_feedback(
        self,
        journey_snapshot: dict[str, Any],
        checkin_data: dict[str, Any],
    ) -> CareJourneyAdjustmentOutput:
        """Generate adaptive guidance and optional task suggestions from a daily check-in."""
        user_prompt = (
            f"Journey Context:\n{json.dumps(journey_snapshot, default=str)}\n\n"
            f"Latest Daily Check-in:\n{json.dumps(checkin_data, default=str)}"
        )
        return self.client.generate_structured(
            system_prompt=CARE_JOURNEY_ADJUST_PROMPT,
            user_prompt=user_prompt,
            response_schema=CareJourneyAdjustmentOutput,
            temperature=0.3,
        )
