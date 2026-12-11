"""Main Agent for SAATHI AI with fast direct routing, async execution, and streaming."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, AsyncIterator, Literal, Optional

from agents.agent_orchestrator import AgentOrchestrator
from agents.prompts.system_prompts import (
    MAIN_AGENT_DIRECT_PROMPT,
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

# Keywords indicating the user likely wants a database/specialist action rather than general Q&A.
ACTION_INTENT_PATTERN = re.compile(
    r"\b("
    r"remind|reminder|reminders|appointment|doctor|clinic|medicine|medication|tablet|dose|pill|water|"
    r"routine|morning routine|evening routine|schedule|habit|task|tasks|plan my day|complete|mark done|finish|"
    r"buy|grocery|groceries|shopping|milk|eggs|bread|chore|chores|clean|cleaning|bill|bills|"
    r"check-in|checkin|check in|i'm safe|i am safe|trusted contact|emergency|sos|safety|"
    r"birthday|call mom|call dad|call family|meeting|event|occasion|social|voice|speech"
    r")\b",
    re.IGNORECASE,
)

TELUGU_ACTION_HINTS = (
    "గుర్తు",
    "రిమైండర్",
    "మందు",
    "టాబ్లెట్",
    "నీళ్ళు",
    "నీరు",
    "దినచర్య",
    "రొటీన్",
    "షాపింగ్",
    "సరుకులు",
    "పని",
    "బిల్",
    "సేఫ్",
    "చెక్",
    "పుట్టినరోజు",
    "మీటింగ్",
    "ఫోన్",
    "డాక్టర్",
)


def _detect_telugu_script(text: str) -> bool:
    return any("\u0c00" <= ch <= "\u0c7f" for ch in (text or ""))


def needs_specialist_routing(user_message: str) -> bool:
    """Fast local heuristic: skip multi-agent planning on pure general conversation/Q&A."""
    text = (user_message or "").strip()
    if ACTION_INTENT_PATTERN.search(text):
        return True
    return any(hint in text for hint in TELUGU_ACTION_HINTS)


def build_direct_prompt(user_message: str, context: dict[str, Any], lang: str) -> str:
    history_lines = context.get("chat_history", [])[-4:]
    history_compact = "\n".join(
        f"{item.get('role', 'user')}: {str(item.get('content', ''))[:300]}"
        for item in history_lines
    )
    user_name = context.get("user", {}).get("full_name", "Friend")
    return (
        f"User: {user_name} | Target language: {lang} | DateTime: {context.get('current_datetime', '')}\n"
        + (f"Recent turns:\n{history_compact}\n\n" if history_compact else "")
        + f"Latest message: {user_message}"
    )


class MainAgent:
    """Primary conversational interface with fast direct path and selective orchestration."""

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

    def _preferred_lang(self, user_message: str, context: dict[str, Any]) -> Literal["en", "te"]:
        if _detect_telugu_script(user_message) or context.get("user", {}).get("preferred_language") == "te":
            return "te"
        return "en"

    def _unconfigured_response(self) -> MainAgentResponse:
        return MainAgentResponse(
            reply=(
                "Gemini AI is not configured yet. Please add your `GEMINI_API_KEY` in `backend/.env` "
                "(https://aistudio.google.com/apikey) and restart the backend. "
                "All non-AI features—Dashboard, Medications, Reminders, Routines, Safety, SOS, Household, Social, and Voice Transcription—work normally."
            ),
            response_language="en",
            ai_configured=False,
            agents_used=["main"],
            error="GEMINI_API_KEY is missing or set to placeholder.",
        )

    def plan_and_delegate(
        self,
        user_message: str,
        context: dict[str, Any],
    ) -> tuple[Optional[MainAgentPlan], Optional[OrchestratorResult], Optional[MainAgentResponse]]:
        """Sync planner & fast direct handler (used by sync callers and tests)."""
        t0 = time.perf_counter()
        preferred_lang = self._preferred_lang(user_message, context)

        if not self.client.is_configured():
            return None, None, self._unconfigured_response()

        # Fast path: route simple/general questions directly to MainAgent without orchestrator.
        if not needs_specialist_routing(user_message) and not context.get("force_planner"):
            try:
                reply_text = self.client.generate_text(
                    system_prompt=MAIN_AGENT_DIRECT_PROMPT,
                    user_prompt=build_direct_prompt(user_message, context, preferred_lang),
                    temperature=0.4,
                )
                logger.info(
                    "MainAgent fast direct reply in %.1f ms (lang=%s)",
                    (time.perf_counter() - t0) * 1000,
                    preferred_lang,
                )
                return (
                    MainAgentPlan(
                        intent_summary="General conversation",
                        response_language=preferred_lang,
                        subtasks=[],
                        direct_reply=reply_text,
                    ),
                    None,
                    MainAgentResponse(
                        reply=reply_text,
                        response_language=preferred_lang,
                        ai_configured=True,
                        agents_used=["main"],
                    ),
                )
            except GeminiConfigurationError as exc:
                return None, None, MainAgentResponse(
                    reply=str(exc), response_language=preferred_lang, ai_configured=False, agents_used=["main"], error=str(exc)
                )
            except Exception as exc:
                logger.exception("MainAgent fast direct failed: %s", exc)
                return None, None, MainAgentResponse(
                    reply=f"I could not reach the Gemini AI service right now: {exc}",
                    response_language=preferred_lang,
                    ai_configured=True,
                    agents_used=["main"],
                    error=str(exc),
                )

        try:
            history_lines = context.get("chat_history", [])[-4:]
            planner_prompt = (
                f"User: {json.dumps(context.get('user', {}), default=str)}\n"
                f"LocalTime: {context.get('current_datetime', 'unknown')}\n"
                f"History: {json.dumps(history_lines, default=str)}\n"
                f"Summary: {json.dumps(context.get('summary', {}), default=str)}\n"
                f"Message: {user_message}"
            )
            plan = self.client.generate_structured(
                system_prompt=MAIN_AGENT_PLANNER_PROMPT,
                user_prompt=planner_prompt,
                response_schema=MainAgentPlan,
                temperature=0.2,
            )
        except GeminiConfigurationError as exc:
            return None, None, MainAgentResponse(
                reply=str(exc), response_language=preferred_lang, ai_configured=False, agents_used=["main"], error=str(exc)
            )
        except Exception as exc:
            logger.exception("MainAgent planning failed: %s", exc)
            return None, None, MainAgentResponse(
                reply=f"I could not reach the Gemini AI service to process your message right now. Details: {exc}",
                response_language=preferred_lang,
                ai_configured=True,
                agents_used=["main"],
                error=str(exc),
            )

        resp_lang: Literal["en", "te"] = (
            "te" if (_detect_telugu_script(user_message) or plan.response_language == "te") else "en"
        )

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
                reply_text = self.client.generate_text(
                    system_prompt=MAIN_AGENT_DIRECT_PROMPT,
                    user_prompt=build_direct_prompt(user_message, context, resp_lang),
                )
            logger.info("MainAgent planner->general in %.1f ms", (time.perf_counter() - t0) * 1000)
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
        logger.info(
            "MainAgent orchestrated %s in %.1f ms",
            orchestrator_result.agents_invoked,
            (time.perf_counter() - t0) * 1000,
        )
        return plan, orchestrator_result, None

    async def plan_and_delegate_async(
        self,
        user_message: str,
        context: dict[str, Any],
    ) -> tuple[Optional[MainAgentPlan], Optional[OrchestratorResult], Optional[MainAgentResponse]]:
        """Async version of plan_and_delegate using non-blocking Gemini async client when available."""
        if not hasattr(self.client, "generate_text_async"):
            return self.plan_and_delegate(user_message, context)

        t0 = time.perf_counter()
        preferred_lang = self._preferred_lang(user_message, context)

        if not self.client.is_configured():
            return None, None, self._unconfigured_response()

        if not needs_specialist_routing(user_message) and not context.get("force_planner"):
            try:
                reply_text = await self.client.generate_text_async(
                    system_prompt=MAIN_AGENT_DIRECT_PROMPT,
                    user_prompt=build_direct_prompt(user_message, context, preferred_lang),
                    temperature=0.4,
                )
                logger.info(
                    "MainAgent async fast direct in %.1f ms (lang=%s)",
                    (time.perf_counter() - t0) * 1000,
                    preferred_lang,
                )
                return (
                    MainAgentPlan(
                        intent_summary="General conversation",
                        response_language=preferred_lang,
                        subtasks=[],
                        direct_reply=reply_text,
                    ),
                    None,
                    MainAgentResponse(
                        reply=reply_text,
                        response_language=preferred_lang,
                        ai_configured=True,
                        agents_used=["main"],
                    ),
                )
            except Exception as exc:
                logger.exception("MainAgent async direct failed: %s", exc)
                return None, None, MainAgentResponse(
                    reply=f"AI service unavailable right now: {exc}",
                    response_language=preferred_lang,
                    ai_configured=True,
                    agents_used=["main"],
                    error=str(exc),
                )

        try:
            history_lines = context.get("chat_history", [])[-4:]
            planner_prompt = (
                f"User: {json.dumps(context.get('user', {}), default=str)}\n"
                f"LocalTime: {context.get('current_datetime', 'unknown')}\n"
                f"History: {json.dumps(history_lines, default=str)}\n"
                f"Summary: {json.dumps(context.get('summary', {}), default=str)}\n"
                f"Message: {user_message}"
            )
            plan = await self.client.generate_structured_async(
                system_prompt=MAIN_AGENT_PLANNER_PROMPT,
                user_prompt=planner_prompt,
                response_schema=MainAgentPlan,
                temperature=0.2,
            )
        except Exception as exc:
            logger.exception("MainAgent async planning failed: %s", exc)
            return None, None, MainAgentResponse(
                reply=f"I could not reach the Gemini AI service right now. Details: {exc}",
                response_language=preferred_lang,
                ai_configured=True,
                agents_used=["main"],
                error=str(exc),
            )

        resp_lang: Literal["en", "te"] = (
            "te" if (_detect_telugu_script(user_message) or plan.response_language == "te") else "en"
        )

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
                reply_text = await self.client.generate_text_async(
                    system_prompt=MAIN_AGENT_DIRECT_PROMPT,
                    user_prompt=build_direct_prompt(user_message, context, resp_lang),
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
        logger.info(
            "MainAgent async orchestrated %s in %.1f ms",
            orchestrator_result.agents_invoked,
            (time.perf_counter() - t0) * 1000,
        )
        return plan, orchestrator_result, None

    async def stream_direct_reply(
        self,
        user_message: str,
        context: dict[str, Any],
    ) -> AsyncIterator[str]:
        """Stream progressive text tokens for general queries without multi-agent overhead."""
        lang = self._preferred_lang(user_message, context)
        prompt = build_direct_prompt(user_message, context, lang)
        if hasattr(self.client, "stream_text_async"):
            async for chunk in self.client.stream_text_async(
                system_prompt=MAIN_AGENT_DIRECT_PROMPT,
                user_prompt=prompt,
                temperature=0.4,
            ):
                yield chunk
            return
        yield self.client.generate_text(system_prompt=MAIN_AGENT_DIRECT_PROMPT, user_prompt=prompt)

    def _deterministic_synthesis(
        self,
        orchestrator_result: OrchestratorResult,
        executed_actions: list[ExecutedActionResult],
    ) -> Optional[str]:
        """Instant grounded summary when execution results are clear English readouts."""
        if not executed_actions:
            return orchestrator_result.combined_summary or None
        succeeded = [a for a in executed_actions if a.success]
        failed = [a for a in executed_actions if not a.success]
        parts: list[str] = []
        if orchestrator_result.combined_summary:
            parts.append(orchestrator_result.combined_summary)
        if succeeded:
            parts.append("Saved: " + "; ".join(a.message for a in succeeded))
        if failed:
            parts.append("Could not save: " + "; ".join(a.message for a in failed))
        if orchestrator_result.errors:
            parts.append("Notes: " + "; ".join(orchestrator_result.errors))
        return "\n".join(parts).strip()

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

        # Fast grounded synthesis in English avoids a 3rd redundant LLM call when actions are simple.
        if response_language == "en" and executed_actions and not orchestrator_result.errors:
            fast_reply = self._deterministic_synthesis(orchestrator_result, executed_actions)
            if fast_reply:
                return MainAgentResponse(
                    reply=fast_reply,
                    response_language="en",
                    ai_configured=True,
                    agents_used=agents_used,
                    proposed_actions=orchestrator_result.proposed_actions,
                    executed_actions=executed_actions,
                )

        try:
            synth_prompt = (
                f"Language: {response_language}\n"
                f"User: {user_message}\n"
                f"Summaries: {orchestrator_result.combined_summary or 'None'}\n"
                f"Executed: {json.dumps([a.model_dump() for a in executed_actions], default=str)}\n"
                f"Errors: {json.dumps(orchestrator_result.errors)}"
            )
            final_text = self.client.generate_text(
                system_prompt=MAIN_AGENT_SYNTHESIS_PROMPT,
                user_prompt=synth_prompt,
                temperature=0.3,
            )
        except Exception as exc:
            logger.warning("Synthesis fallback triggered (%s); building deterministic reply.", exc)
            final_text = self._deterministic_synthesis(orchestrator_result, executed_actions) or "Your request was processed."

        return MainAgentResponse(
            reply=final_text,
            response_language=response_language,
            ai_configured=True,
            agents_used=agents_used,
            proposed_actions=orchestrator_result.proposed_actions,
            executed_actions=executed_actions,
            error="; ".join(orchestrator_result.errors) if orchestrator_result.errors else None,
        )
