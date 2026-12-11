"""Pydantic structured schemas for SAATHI AI multi-agent communication."""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

AgentName = Literal[
    "main",
    "routine",
    "health_reminder",
    "household",
    "safety",
    "social_connection",
    "voice",
    "memory",
    "general",
]

ActionType = Literal[
    "create_reminder",
    "complete_reminder",
    "list_reminders",
    "create_routine_task",
    "complete_routine_task",
    "list_routine_tasks",
    "add_shopping_item",
    "remove_shopping_item",
    "toggle_shopping_item",
    "create_household_task",
    "complete_household_task",
    "list_household",
    "create_safety_checkin",
    "confirm_safety_checkin",
    "list_safety_checkins",
    "add_trusted_contact",
    "create_social_reminder",
    "list_social_reminders",
    "save_memory",
    "delete_memory",
    "list_memories",
]


class AgentAction(BaseModel):
    """A concrete structured action proposed by a specialized agent for backend execution."""

    action_type: ActionType
    agent: AgentName
    payload: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""


class ExecutedActionResult(BaseModel):
    """Result returned by backend services after attempting an AgentAction in the DB."""

    action_type: ActionType
    agent: AgentName
    success: bool
    message: str
    record_id: Optional[int] = None
    data: Optional[dict[str, Any]] = None


class SubTaskAssignment(BaseModel):
    """A routed sub-task from MainAgent to a specialized agent via AgentOrchestrator."""

    agent: AgentName
    instruction: str


class MainAgentPlan(BaseModel):
    """Structured intent analysis produced by MainAgent."""

    intent_summary: str
    response_language: Literal["en", "te"] = "en"
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    subtasks: list[SubTaskAssignment] = Field(default_factory=list)
    direct_reply: Optional[str] = None


class SpecialistAgentOutput(BaseModel):
    """Standardized output returned by every specialized agent."""

    agent: AgentName
    success: bool = True
    message: str
    actions: list[AgentAction] = Field(default_factory=list)
    safety_notice: Optional[str] = None
    error: Optional[str] = None


class OrchestratorResult(BaseModel):
    """Combined output returned by AgentOrchestrator to MainAgent / backend."""

    success: bool
    agents_invoked: list[AgentName] = Field(default_factory=list)
    proposed_actions: list[AgentAction] = Field(default_factory=list)
    agent_outputs: list[SpecialistAgentOutput] = Field(default_factory=list)
    combined_summary: str = ""
    errors: list[str] = Field(default_factory=list)


class MainAgentResponse(BaseModel):
    """Final structured response returned by MainAgent to the backend chat service."""

    reply: str
    response_language: Literal["en", "te"] = "en"
    ai_configured: bool = True
    needs_clarification: bool = False
    agents_used: list[AgentName] = Field(default_factory=list)
    proposed_actions: list[AgentAction] = Field(default_factory=list)
    executed_actions: list[ExecutedActionResult] = Field(default_factory=list)
    error: Optional[str] = None


class VoiceTranscriptionResult(BaseModel):
    """Structured speech-to-text result from VoiceAgent."""

    success: bool
    text: str = ""
    detected_language: str = "en"
    language_probability: float = 0.0
    duration_seconds: Optional[float] = None
    model_name: str = "small"
    error: Optional[str] = None
