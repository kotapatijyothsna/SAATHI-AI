"""Main Agent for SAATHI AI."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal, Optional

from agents.agent_orchestrator import AgentOrchestrator
from agents.memory_agent import MemoryAgent
from agents.prompts.system_prompts import (
    MAIN_AGENT_PLANNER_PROMPT,
    MAIN_AGENT_SYNTHESIS_PROMPT,
)
from agents.schemas.agent_schemas import (
    AgentName,
    ExecutedActionResult,
    MainAgentPlan,
    MainAgentResponse,
    OrchestratorResult,
)
from agents.tools.gemini_client import (
    GeminiClientWrapper,
    GeminiConfigurationError,
    gemini_client,
)

logger = logging.getLogger("saathi.agents.main")


def _detect_telugu_script(text: str) -> bool:
    return any("\u0c00" <= ch <= "\u0c7f" for ch in text)


class MainAgent:
    """Primary conversational interface that plans, delegates, and synthesizes honest responses."""

    name: AgentName = "main"

    def __init__(
        self,
        client: Optional[GeminiClientWrapper] = None,
        orchestrator: Optional[AgentOrchestrator] = None,
    ):
        self.client = client or gemini_client
        self.orchestrator = orchestrator or AgentOrchestrator(self.client)

    def is_ai_configured(self) -> bool:
        return self.client.is_configured()

    def plan_and_delegate(
        self,
        user_message: str,
        context: dict[str, Any],
    ) -> tuple[Optional[MainAgentPlan], Optional[OrchestratorResult], Optional[MainAgentResponse]]:
        """Analyze user intent and coordinate specialist agents via the orchestrator."""
        preferred_lang: Literal["en", "te"] = (
            "te"
            if (_detect_telugu_script(user_message) or context.get("user", {}).get("preferred_language") == "te")
            else "en"
        )

        if not self.client.is_configured():
            return (
                None,
                None,
                MainAgentResponse(
                    reply=(
                        "Gemini AI is not configured yet. Please add your `GEMINI_API_KEY` in `backend/.env` "
                        "(you can get one from Google AI Studio at https://aistudio.google.com/apikey) and restart the backend. "
                        "All non-AI features—Dashboard, Reminders, Routines, Safety, Household, Social, Memory, and Voice Transcription—continue to work normally."
                    ),
                    response_language="en",
                    ai_configured=False,
                    agents_used=["main"],
                    error="GEMINI_API_KEY is missing or set to placeholder.",
                ),
            )

        approved_memories = MemoryAgent.get_approved_preferences(
            context.get("memories", []),
            bool(context.get("memory_consent", False)),
        )

        try:
            history_lines = context.get("chat_history", [])
            planner_prompt = (
                f"User profile: {json.dumps(context.get('user', {}), default=str)}\n"
                f"User-approved memories: {json.dumps(approved_memories, default=str)}\n"
                f"Current local datetime: {context.get('current_datetime', 'unknown')}\n"
                f"Recent conversation: {json.dumps(history_lines[-6:], default=str)}\n"
                f"Dashboard snapshot: {json.dumps(context.get('summary', {}), default=str)}\n\n"
                f"Latest user message: {user_message}"
            )
            plan = self.client.generate_structured(
                system_prompt=MAIN_AGENT_PLANNER_PROMPT,
                user_prompt=planner_prompt,
                response_schema=MainAgentPlan,
                temperature=0.2,
            )
        except GeminiConfigurationError as exc:
            return (
                None,
                None,
                MainAgentResponse(
                    reply=str(exc),
                    response_language=preferred_lang,
                    ai_configured=False,
                    agents_used=["main"],
                    error=str(exc),
                ),
            )
        except Exception as exc:
            logger.exception("MainAgent planning failed: %s", exc)
            return (
                None,
                None,
                MainAgentResponse(
                    reply=(
                        "I could not reach the Gemini AI service to process your message right now. "
                        f"Details: {exc}"
                    ),
                    response_language=preferred_lang,
                    ai_configured=True,
                    agents_used=["main"],
                    error=str(exc),
                ),
            )

        resp_lang: Literal["en", "te"] = "te" if (_detect_telugu_script(user_message) or plan.response_language == "te") else "en"

        if plan.needs_clarification and plan.clarification_question:
            return (
                plan,
                None,
                MainAgentResponse(
                    reply=plan.clarification_question,
                    response_language=resp_lang,
                    ai_configured=True,
                    needs_clarification=True,
                    agents_used=["main"],
                ),
            )

        specialist_subtasks = [st for st in plan.subtasks if st.agent not in ("main", "general")]
        if not specialist_subtasks:
            reply_text = plan.direct_reply
            if not reply_text:
                try:
                    reply_text = self.client.generate_text(
                        system_prompt=(
                            f"You are SAATHI AI, a warm, helpful life companion. Reply in "
                            f"{'Telugu (te)' if resp_lang == 'te' else 'English (en)'}. "
                            "Reply concisely and helpfully based on user context and approved memories. "
                            "Never claim you saved reminders or tasks unless they were actually saved."
                        ),
                        user_prompt=(
                            f"Approved memories: {json.dumps(approved_memories, default=str)}\n"
                            f"User context: {json.dumps(context.get('summary', {}), default=str)}\n"
                            f"User message: {user_message}"
                        ),
                    )
                except Exception as exc:
                    logger.exception("MainAgent general chat failed: %s", exc)
                    return (
                        plan,
                        None,
                        MainAgentResponse(
                            reply=f"I encountered an error generating a reply: {exc}",
                            response_language=resp_lang,
                            ai_configured=True,
                            agents_used=["main"],
                            error=str(exc),
                        ),
                    )
            return (
                plan,
                None,
                MainAgentResponse(
                    reply=reply_text,
                    response_language=resp_lang,
                    ai_configured=True,
                    agents_used=["main"],
                ),
            )

        orchestrator_result = self.orchestrator.coordinate(specialist_subtasks, context)
        return plan, orchestrator_result, None

    def finalize_response(
        self,
        user_message: str,
        orchestrator_result: OrchestratorResult,
        executed_actions: list[ExecutedActionResult],
        response_language: Literal["en", "te"] = "en",
    ) -> MainAgentResponse:
        """Synthesize the final user-facing reply strictly grounded in actual DB execution results."""
        agents_used: list[AgentName] = ["main", *orchestrator_result.agents_invoked]
        if _detect_telugu_script(user_message):
            response_language = "te"

        succeeded = [a for a in executed_actions if a.success]
        failed = [a for a in executed_actions if not a.success]

        try:
            synth_prompt = (
                f"Requested response_language: {response_language}\n"
                f"User message: {user_message}\n\n"
                f"Specialist agent summaries:\n{orchestrator_result.combined_summary or 'None'}\n\n"
                f"Actual database execution results:\n"
                f"{json.dumps([a.model_dump() for a in executed_actions], default=str)}\n\n"
                f"Orchestrator errors: {json.dumps(orchestrator_result.errors)}"
            )
            final_text = self.client.generate_text(
                system_prompt=MAIN_AGENT_SYNTHESIS_PROMPT,
                user_prompt=synth_prompt,
                temperature=0.3,
            )
        except Exception as exc:
            logger.warning("Synthesis fallback triggered (%s); building deterministic reply.", exc)
            parts: list[str] = []
            if orchestrator_result.combined_summary:
                parts.append(orchestrator_result.combined_summary)
            if succeeded:
                parts.append("Saved: " + "; ".join(a.message for a in succeeded))
            if failed:
                parts.append("Could not save: " + "; ".join(a.message for a in failed))
            if orchestrator_result.errors:
                parts.append("Errors: " + "; ".join(orchestrator_result.errors))
            final_text = "\n".join(parts) or "Your request was processed."

        return MainAgentResponse(
            reply=final_text,
            response_language=response_language,
            ai_configured=True,
            agents_used=agents_used,
            proposed_actions=orchestrator_result.proposed_actions,
            executed_actions=executed_actions,
            error="; ".join(orchestrator_result.errors) if orchestrator_result.errors else None,
        )
