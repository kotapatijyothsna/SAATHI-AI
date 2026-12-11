# SAATHI AI – Multi-Agent Architecture (`agents/`)

All AI reasoning, prompt definitions, Pydantic agent schemas, and orchestration live inside `agents/`, strictly separated from `backend/` API/database code and `frontend/` UI code.

## Active Agents (Phase 1 & Phase 2)
- **`main_agent.py` (`MainAgent`)**: Multilingual (English & Telugu) natural-language planner, context manager, clarifier, and honest response synthesizer grounded in actual backend DB execution results.
- **`agent_orchestrator.py` (`AgentOrchestrator`)**: Routes sub-tasks across all specialized agents, coordinates multi-domain requests, aggregates structured `AgentAction`s, and isolates errors.
- **`routine_agent.py` (`RoutineAgent`)**: Morning, evening, and daily routine planning, completion, and suggestions.
- **`health_reminder_agent.py` (`HealthReminderAgent`)**: Smart, medication (strictly user-instructed), appointment, and water reminders with non-diagnostic medical safety guardrails.
- **`household_agent.py` (`HouseholdAgent`)**: Shopping lists, grocery items, chores, cleaning schedules, and bill reminders.
- **`safety_agent.py` (`SafetyAgent`)**: Consent-based safety check-ins, grace periods, trusted contacts, and clearly labeled test mode (never claims fall detection or contacts emergency services automatically).
- **`social_connection_agent.py` (`SocialConnectionAgent`)**: Birthday reminders, family call reminders, important occasions, and social connection suggestions.
- **`voice_agent.py` (`VoiceAgent`)**: Multilingual English & Telugu speech-to-text via `faster-whisper` (`small`, `cpu`, `int8`), loaded once in memory with concurrency control and file validation.
- **`memory_agent.py` (`MemoryAgent`)**: Consent-based personal memory storage and retrieval supplying user-approved preferences to `MainAgent` while blocking sensitive secrets.
