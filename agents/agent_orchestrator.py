"""Central Agent Orchestrator for SAATHI AI."""

from __future__ import annotations

import logging
from typing import Any, Optional

from agents.health_reminder_agent import HealthReminderAgent
from agents.household_agent import HouseholdAgent
from agents.memory_agent import MemoryAgent
from agents.routine_agent import RoutineAgent
from agents.safety_agent import SafetyAgent
from agents.schemas.agent_schemas import (
    AgentAction,
    AgentName,
    OrchestratorResult,
    SpecialistAgentOutput,
    SubTaskAssignment,
)
from agents.social_connection_agent import SocialConnectionAgent
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client
from agents.voice_agent import VoiceAgent

logger = logging.getLogger("saathi.orchestrator")


class AgentOrchestrator:
    """Routes tasks from MainAgent to specialized agents and combines their results."""

    def __init__(self, client: Optional[GeminiClientWrapper] = None):
        self.client = client or gemini_client
        self.registry = {
            "routine": RoutineAgent(self.client),
            "health_reminder": HealthReminderAgent(self.client),
            "household": HouseholdAgent(self.client),
            "safety": SafetyAgent(self.client),
            "social_connection": SocialConnectionAgent(self.client),
            "voice": VoiceAgent(),
            "memory": MemoryAgent(self.client),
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
