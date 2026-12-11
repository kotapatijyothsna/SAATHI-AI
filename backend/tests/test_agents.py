"""Multi-agent unit and integration tests for SAATHI AI."""

from agents.agent_orchestrator import AgentOrchestrator
from agents.health_reminder_agent import (
    HealthReminderActionPayload,
    HealthReminderAgent,
    HealthReminderLLMResponse,
)
from agents.household_agent import HouseholdActionPayload, HouseholdLLMResponse
from agents.main_agent import MainAgent
from agents.routine_agent import RoutineActionPayload, RoutineAgent, RoutineLLMResponse
from agents.schemas.agent_schemas import MainAgentPlan, SubTaskAssignment
from backend.app.services import chat_service
from backend.tests.conftest import register_and_auth


class FakeGeminiClient:
    """Deterministic fake Gemini client returning schema-validated responses."""

    def __init__(self, configured: bool = True):
        self._configured = configured

    def is_configured(self) -> bool:
        return self._configured

    def refresh_config(self, api_key=None, model_name=None):
        pass

    def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        if response_schema is MainAgentPlan:
            return MainAgentPlan(
                intent_summary="Add milk to shopping list and set 8 PM water reminder",
                subtasks=[
                    SubTaskAssignment(agent="household", instruction="Add milk to shopping list"),
                    SubTaskAssignment(agent="health_reminder", instruction="Remind me to drink water at 8 PM"),
                ],
            )
        if response_schema is HouseholdLLMResponse:
            return HouseholdLLMResponse(
                message="Adding milk to your shopping list.",
                actions=[HouseholdActionPayload(action_type="add_shopping_item", name="Milk", quantity="1")],
            )
        if response_schema is HealthReminderLLMResponse:
            return HealthReminderLLMResponse(
                message="Scheduling a water reminder for 8 PM.",
                actions=[
                    HealthReminderActionPayload(
                        action_type="create_reminder",
                        title="Drink water",
                        category="water",
                        remind_at="2026-12-11T20:00:00",
                    )
                ],
            )
        if response_schema is RoutineLLMResponse:
            return RoutineLLMResponse(
                message="Adding morning stretch.",
                actions=[
                    RoutineActionPayload(
                        action_type="create_routine_task",
                        title="Morning stretch",
                        routine_type="morning",
                        scheduled_time="07:00",
                    )
                ],
            )
        raise AssertionError(f"Unexpected schema {response_schema}")

    def generate_text(self, system_prompt, user_prompt, temperature=0.3):
        return "Done! I added Milk to your shopping list and created your 8 PM Drink water reminder."


def test_missing_gemini_key_does_not_fake_success(client, monkeypatch):
    headers = register_and_auth(client, "nokey@example.com")
    monkeypatch.setenv("GEMINI_API_KEY", "")

    # Force unconfigured settings check
    from backend.app.config import get_settings
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")

    resp = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "Create a reminder for 8 PM"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ai_configured"] is False
    assert data["executed_actions"] == []
    assert "GEMINI_API_KEY" in data["assistant_message"]["content"]


def test_health_agent_safety_refusal():
    agent = HealthReminderAgent(client=FakeGeminiClient())
    out = agent.handle("I have a fever, what medicine should I take?", {})
    assert out.success is True
    assert out.actions == []
    assert out.safety_notice is not None
    assert "cannot diagnose" in out.message.lower()


def test_orchestrator_multi_agent_and_db_execution(client, test_db_session):
    headers = register_and_auth(client, "multi@example.com")
    fake_client = FakeGeminiClient(configured=True)
    orchestrator = AgentOrchestrator(client=fake_client)
    main_agent = MainAgent(client=fake_client, orchestrator=orchestrator)

    from backend.app.models.user import User
    user = test_db_session.query(User).filter(User.email == "multi@example.com").first()

    chat_resp = chat_service.process_chat_message(
        test_db_session,
        user,
        "Add milk to my shopping list and remind me to drink water at 8 PM",
        agent_instance=main_agent,
    )

    assert chat_resp.ai_configured is True
    assert "household" in chat_resp.agents_used
    assert "health_reminder" in chat_resp.agents_used
    assert len(chat_resp.executed_actions) == 2
    assert all(a.success for a in chat_resp.executed_actions)

    # Verify records actually persisted in SQLite via API
    shopping = client.get("/api/household/shopping", headers=headers).json()
    reminders = client.get("/api/reminders", headers=headers).json()
    assert any(item["name"] == "Milk" for item in shopping)
    assert any(rem["title"] == "Drink water" for rem in reminders)


def test_routine_agent_produces_valid_action():
    agent = RoutineAgent(client=FakeGeminiClient())
    out = agent.handle("Add morning stretch at 7 AM", {"routine_tasks": []})
    assert out.success is True
    assert len(out.actions) == 1
    assert out.actions[0].action_type == "create_routine_task"
    assert out.actions[0].payload["routine_type"] == "morning"
