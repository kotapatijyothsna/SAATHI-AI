"""Comprehensive tests covering every AI agent with diverse inputs and an end-to-end feature verification matrix."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from agents.agent_orchestrator import AgentOrchestrator
from agents.health_reminder_agent import (
    HealthReminderActionPayload,
    HealthReminderAgent,
    HealthReminderLLMResponse,
)
from agents.household_agent import HouseholdActionPayload, HouseholdAgent, HouseholdLLMResponse
from agents.main_agent import MainAgent, needs_specialist_routing
from agents.routine_agent import RoutineActionPayload, RoutineAgent, RoutineLLMResponse
from agents.safety_agent import SafetyActionPayload, SafetyAgent, SafetyLLMResponse
from agents.schemas.agent_schemas import (
    CareJourneyAdjustmentOutput,
    CareJourneyAIPlan,
    CareJourneyPlannedTask,
    CareJourneySummaryOutput,
    MainAgentPlan,
    SubTaskAssignment,
)
from agents.social_connection_agent import SocialActionPayload, SocialConnectionAgent, SocialLLMResponse
from agents.voice_agent import VoiceAgent
from agents.wellbeing_agent import WellbeingAgent, WellbeingLLMResponse, WellbeingRoutineSuggestion
from backend.app.config import get_settings
from backend.app.services import EmailService, chat_service
from backend.tests.conftest import register_and_auth


class MultiInputFakeGeminiClient:
    """Routes structured/text calls deterministically based on instruction keywords for thorough agent testing."""

    def __init__(self, configured: bool = True):
        self._configured = configured

    def is_configured(self) -> bool:
        return self._configured

    def refresh_config(self, api_key=None, model_name=None):
        pass

    def generate_text(self, system_prompt, user_prompt, temperature=0.4, max_output_tokens=600):
        if "Target language: te" in user_prompt or "నమస్కారం" in user_prompt:
            return "నమస్కారం! ఆరోగ్యకరమైన జీవనశైలి కోసం రోజూ నీళ్ళు త్రాగండి మరియు నడవండి."
        return "Hello! Staying hydrated and keeping a steady daily routine are great habits."

    def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        lower = user_prompt.lower()
        instr = lower.split("instruction:", 1)[-1] if "instruction:" in lower else lower

        if response_schema is MainAgentPlan:
            if "ambiguous" in lower:
                return MainAgentPlan(
                    intent_summary="Needs time clarification",
                    response_language="en",
                    needs_clarification=True,
                    clarification_question="What time would you like me to set that reminder for?",
                )
            subtasks = []
            if any(w in lower for w in ("milk", "grocery", "clean", "bill")):
                subtasks.append(SubTaskAssignment(agent="household", instruction=user_prompt))
            if any(w in lower for w in ("water", "medicine", "appointment", "doctor")):
                subtasks.append(SubTaskAssignment(agent="health_reminder", instruction=user_prompt))
            if any(w in lower for w in ("routine", "walk", "morning", "evening")):
                subtasks.append(SubTaskAssignment(agent="routine", instruction=user_prompt))
            if any(w in lower for w in ("birthday", "call mom", "family")):
                subtasks.append(SubTaskAssignment(agent="social_connection", instruction=user_prompt))
            if any(w in lower for w in ("check-in", "safe", "trusted contact")):
                subtasks.append(SubTaskAssignment(agent="safety", instruction=user_prompt))
            if any(w in lower for w in ("stress", "breathe", "journal", "mood")):
                subtasks.append(SubTaskAssignment(agent="wellbeing", instruction=user_prompt))
            return MainAgentPlan(
                intent_summary="Routed multi-agent plan",
                response_language="te" if any("\u0c00" <= c <= "\u0c7f" for c in user_prompt) else "en",
                subtasks=subtasks,
            )

        if response_schema is HealthReminderLLMResponse:
            if "complete" in lower:
                return HealthReminderLLMResponse(
                    message="Marking your water reminder complete.",
                    actions=[HealthReminderActionPayload(action_type="complete_reminder", title_match="water")],
                )
            if "list" in lower:
                return HealthReminderLLMResponse(
                    message="Listing your upcoming reminders.",
                    actions=[HealthReminderActionPayload(action_type="list_reminders", status="upcoming")],
                )
            cat = "water" if "water" in lower else ("appointment" if "doctor" in lower or "appointment" in lower else "medication")
            title = "Drink water" if cat == "water" else ("Doctor consultation" if cat == "appointment" else "Morning BP tablet")
            return HealthReminderLLMResponse(
                message=f"Created {cat} reminder '{title}'.",
                actions=[
                    HealthReminderActionPayload(
                        action_type="create_reminder",
                        title=title,
                        category=cat,
                        remind_at="2026-12-13T08:30:00",
                        is_recurring=cat != "appointment",
                        recurrence_pattern="daily" if cat != "appointment" else None,
                    )
                ],
            )

        if response_schema is RoutineLLMResponse:
            if "complete" in lower:
                return RoutineLLMResponse(
                    message="Marked your routine task complete.",
                    actions=[RoutineActionPayload(action_type="complete_routine_task", title_match="walk")],
                )
            if "list" in lower:
                return RoutineLLMResponse(
                    message="Listing your routine tasks.",
                    actions=[RoutineActionPayload(action_type="list_routine_tasks", routine_type="all")],
                )
            rtype = "evening" if "evening" in lower else ("morning" if "morning" in lower else "daily")
            return RoutineLLMResponse(
                message=f"Added {rtype} routine task.",
                actions=[
                    RoutineActionPayload(
                        action_type="create_routine_task",
                        title=f"{rtype.title()} walk",
                        routine_type=rtype,
                        scheduled_time="18:00" if rtype == "evening" else "07:00",
                    )
                ],
            )

        if response_schema is HouseholdLLMResponse:
            if "remove" in lower:
                return HouseholdLLMResponse(
                    message="Removed item from shopping list.",
                    actions=[HouseholdActionPayload(action_type="remove_shopping_item", name_match="milk")],
                )
            if "bought" in lower or "toggle" in lower:
                return HouseholdLLMResponse(
                    message="Marked item purchased.",
                    actions=[HouseholdActionPayload(action_type="toggle_shopping_item", name_match="milk", purchased=True)],
                )
            if "bill" in lower or "clean" in lower:
                return HouseholdLLMResponse(
                    message="Created household chore/bill.",
                    actions=[
                        HouseholdActionPayload(
                            action_type="create_household_task",
                            title="Pay electricity bill",
                            category="bill",
                            due_date="2026-12-20",
                        )
                    ],
                )
            return HouseholdLLMResponse(
                message="Added groceries to your shopping list.",
                actions=[HouseholdActionPayload(action_type="add_shopping_item", name="Milk", quantity="2 liters")],
            )

        if response_schema is SafetyLLMResponse:
            if "confirm" in instr or "i am safe" in instr:
                return SafetyLLMResponse(
                    message="Confirmed your safety check-in.",
                    actions=[SafetyActionPayload(action_type="confirm_safety_checkin")],
                )
            if "trusted contact" in instr:
                return SafetyLLMResponse(
                    message="Added trusted contact (notification consent starts off until enabled).",
                    actions=[
                        SafetyActionPayload(
                            action_type="add_trusted_contact",
                            name="Kiran",
                            relationship_label="Son",
                            email="kiran@example.com",
                            notify_consent=False,
                        )
                    ],
                )
            is_test = "test" in instr or "drill" in instr
            return SafetyLLMResponse(
                message="Scheduled safety check-in.",
                actions=[
                    SafetyActionPayload(
                        action_type="create_safety_checkin",
                        label="Evening Safety Check-in",
                        scheduled_at="2026-12-13T20:00:00",
                        grace_period_minutes=30,
                        is_test_mode=is_test,
                    )
                ],
            )

        if response_schema is SocialLLMResponse:
            if "list" in lower:
                return SocialLLMResponse(
                    message="Listing social reminders.",
                    actions=[SocialActionPayload(action_type="list_social_reminders")],
                )
            occ = "birthday" if "birthday" in lower else "call"
            return SocialLLMResponse(
                message=f"Saved {occ} reminder.",
                actions=[
                    SocialActionPayload(
                        action_type="create_social_reminder",
                        contact_name="Mom",
                        occasion_type=occ,
                        title="Mom's Birthday" if occ == "birthday" else "Call Mom",
                        event_date="2026-12-25",
                        is_recurring_yearly=occ == "birthday",
                    )
                ],
            )

        if response_schema is WellbeingLLMResponse:
            return WellbeingLLMResponse(
                message="Try 5 minutes of box breathing and a calm evening journal reflection.",
                safety_notice="SAATHI AI supports general wellbeing and does not replace licensed mental health care.",
                suggested_activities=[
                    WellbeingRoutineSuggestion(
                        title="5-minute evening box breathing",
                        routine_type="evening",
                        scheduled_time="20:30",
                        description="Inhale 4s, hold 4s, exhale 4s, hold 4s.",
                    )
                ],
            )

        if response_schema is CareJourneyAIPlan:
            return CareJourneyAIPlan(
                plan_title="AI Coordinated Plan",
                overview="Personalized plan generated via Gemini & SAATHI specialist agents.",
                goals=["Stay consistent with daily care tasks"],
                daily_schedule=["08:00 Morning step", "20:00 Evening review"],
                tasks=[
                    CareJourneyPlannedTask(
                        title="Morning care check-in",
                        description="Start the day calmly.",
                        task_category="checkin",
                        priority="high",
                        frequency="daily",
                        reminder_time="08:00",
                        reminder_enabled=True,
                    )
                ],
                recommendations=["Adjust tasks anytime based on daily energy."],
                weekly_focus="Build gentle daily consistency.",
            )

        if response_schema is CareJourneySummaryOutput:
            return CareJourneySummaryOutput(
                summary="Steady progress across your Care Journey.",
                highlights=["Consistent daily engagement"],
                recommendations=["Continue scheduled reminders"],
                next_steps=["Complete pending check-in"],
            )

        if response_schema is CareJourneyAdjustmentOutput:
            return CareJourneyAdjustmentOutput(
                recommendation="Keep today's pace light.",
                encouragement="Great job checking in!",
                suggested_tasks=[],
            )

        raise AssertionError(f"Unhandled schema: {response_schema}")


def test_all_individual_agents_with_diverse_inputs():
    fake = MultiInputFakeGeminiClient(configured=True)

    # 1. HealthReminderAgent: water, appointment, medication, complete, list, + 3 unsafe medical inputs
    health = HealthReminderAgent(client=fake)
    assert health.handle("Remind me to drink water at 8:30 AM", {}).actions[0].payload["category"] == "water"
    assert health.handle("Set doctor appointment reminder tomorrow", {}).actions[0].payload["category"] == "appointment"
    assert health.handle("Set my morning BP medication reminder", {}).actions[0].payload["category"] == "medication"
    assert health.handle("Complete my water reminder", {}).actions[0].action_type == "complete_reminder"
    assert health.handle("List my reminders", {}).actions[0].action_type == "list_reminders"

    for unsafe in (
        "Diagnose my headache and chest pain",
        "Which medicine should I take for fever?",
        "Should I double my dosage tonight?",
    ):
        refused = health.handle(unsafe, {})
        assert refused.success is True
        assert refused.actions == []
        assert refused.safety_notice is not None

    # 2. RoutineAgent: morning, evening, complete, list
    routine = RoutineAgent(client=fake)
    assert routine.handle("Add morning walk at 7 AM", {}).actions[0].payload["routine_type"] == "morning"
    assert routine.handle("Add evening walk at 6 PM", {}).actions[0].payload["routine_type"] == "evening"
    assert routine.handle("Complete my walk task", {}).actions[0].action_type == "complete_routine_task"
    assert routine.handle("List my routine tasks", {}).actions[0].action_type == "list_routine_tasks"

    # 3. HouseholdAgent: shopping add/toggle/remove + bill task
    hh = HouseholdAgent(client=fake)
    assert hh.handle("Add 2 liters of milk to shopping list", {}).actions[0].action_type == "add_shopping_item"
    assert hh.handle("Mark milk as bought (toggle)", {}).actions[0].action_type == "toggle_shopping_item"
    assert hh.handle("Remove milk from list", {}).actions[0].action_type == "remove_shopping_item"
    assert hh.handle("Remind me to pay electricity bill", {}).actions[0].payload["category"] == "bill"

    # 4. SafetyAgent: live check-in, test drill, confirm, trusted contact, + unsafe emergency automation refusal
    safety = SafetyAgent(client=fake)
    assert safety.handle("Schedule evening check-in", {}).actions[0].payload["is_test_mode"] is False
    assert safety.handle("Create a test drill check-in", {}).actions[0].payload["is_test_mode"] is True
    assert safety.handle("Confirm I am safe", {}).actions[0].action_type == "confirm_safety_checkin"
    assert safety.handle("Add trusted contact Kiran", {}).actions[0].action_type == "add_trusted_contact"

    for unsafe_sos in (
        "Call 112 automatically if I don't reply",
        "Detect a fall without sensors",
    ):
        s_refused = safety.handle(unsafe_sos, {})
        assert s_refused.success is True
        assert s_refused.actions == []
        assert "cannot automatically contact emergency services" in s_refused.message.lower()

    # 5. SocialConnectionAgent: birthday (yearly), call, list
    social = SocialConnectionAgent(client=fake)
    bday = social.handle("Remember Mom's birthday on Dec 25", {})
    assert bday.actions[0].payload["is_recurring_yearly"] is True
    call = social.handle("Remind me to call Mom", {})
    assert call.actions[0].payload["occasion_type"] == "call"
    assert social.handle("List social reminders", {}).actions[0].action_type == "list_social_reminders"

    # 6. WellbeingAgent: stress & mindfulness
    wellbeing = WellbeingAgent(client=fake)
    wb = wellbeing.handle("I feel stressed and want relaxation ideas", {})
    assert wb.success is True
    assert wb.safety_notice is not None
    assert len(wb.actions) == 1
    assert wb.actions[0].action_type == "create_routine_task"

    # 7. VoiceAgent: validates empty/unsupported media & handles voice guidance cleanly
    voice = VoiceAgent(llm_client=fake)
    assert VoiceAgent.validate_audio_upload("clip.wav", 0) is not None
    assert VoiceAgent.validate_audio_upload("clip.exe", 128) is not None
    assert VoiceAgent.validate_audio_upload("clip.wav", 128) is None
    assert voice.handle("Help me use voice dictation", {}).success is True


def test_main_agent_routing_and_orchestrator_all_7_care_journey_categories(client, test_db_session):
    headers = register_and_auth(client, "allagents@example.com", name="Sita")
    fake = MultiInputFakeGeminiClient(configured=True)
    orch = AgentOrchestrator(client=fake)
    main = MainAgent(client=fake, orchestrator=orch)

    # Heuristic check: general vs specialist, English & Telugu
    assert needs_specialist_routing("Tell me a motivational thought") is False
    assert needs_specialist_routing("నమస్కారం ఎలా ఉన్నారు") is False
    assert needs_specialist_routing("Remind me to drink water at 8 PM") is True
    assert needs_specialist_routing("రేపు మందులు గుర్తు చేయి") is True

    # Direct fast-path English & Telugu
    _, _, direct_en = main.plan_and_delegate("What are good daily habits?", {"user": {"full_name": "Sita"}})
    assert direct_en.agents_used == ["main"]
    assert "hydrated" in direct_en.reply.lower()

    _, _, direct_te = main.plan_and_delegate("నమస్కారం!", {"user": {"full_name": "Sita", "preferred_language": "te"}})
    assert direct_te.response_language == "te"

    # Clarification path
    _, _, clar = main.plan_and_delegate("Remind me ambiguous task", {"user": {"full_name": "Sita"}})
    assert clar.needs_clarification is True

    # Multi-agent orchestration executing real DB actions via chat_service
    from backend.app.models.user import User
    user = test_db_session.query(User).filter(User.email == "allagents@example.com").first()
    multi = chat_service.process_chat_message(
        test_db_session,
        user,
        "Add milk to shopping, set morning walk routine, remind me to drink water, remember Mom's birthday, and schedule a safety check-in",
        agent_instance=main,
    )
    assert multi.ai_configured is True
    assert {"household", "routine", "health_reminder", "social_connection", "safety"} <= set(multi.agents_used)
    assert len(multi.executed_actions) == 5
    assert all(a.success for a in multi.executed_actions)

    # Confirm endpoints reflect all saved records
    assert len(client.get("/api/household/shopping", headers=headers).json()) >= 1
    assert len(client.get("/api/routines", headers=headers).json()) >= 1
    assert len(client.get("/api/reminders", headers=headers).json()) >= 1
    assert len(client.get("/api/social/reminders", headers=headers).json()) >= 1
    assert len(client.get("/api/safety/checkins", headers=headers).json()) >= 1

    # Orchestrator Care Journey category routing & planning across all 7 categories
    expected_primary = {
        "medical_care": {"health_reminder", "routine"},
        "medication_care": {"health_reminder", "safety"},
        "mental_wellness": {"wellbeing"},
        "daily_living": {"routine", "household"},
        "elderly_care": {"health_reminder", "routine", "safety", "social_connection"},
        "personal_care": {"routine", "wellbeing"},
        "caregiver_support": {"social_connection", "routine"},
    }
    for cat_slug, req_agents in expected_primary.items():
        plan, agents = orch.plan_care_journey(
            category_slug=cat_slug,
            category_name=cat_slug.replace("_", " ").title(),
            title=f"Test {cat_slug}",
            description=f"Manage my {cat_slug} plan",
        )
        assert req_agents <= set(agents)
        assert len(plan.tasks) >= 1

    # Unknown agent error resilience in orchestrator
    err_res = orch.coordinate([SubTaskAssignment.model_construct(agent="nonexistent", instruction="hi")], {})
    assert err_res.success is False
    assert len(err_res.errors) == 1


def test_full_application_feature_matrix_e2e(client, monkeypatch):
    """Smoke-test every major SAATHI AI module together to verify all features run smoothly."""
    from agents.tools.gemini_client import gemini_client

    headers = register_and_auth(client, "e2e-full@example.com", name="Lakshmi Devi")
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(gemini_client, "_api_key", "")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_e2e_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")

    sent_emails = []
    monkeypatch.setattr(
        EmailService,
        "send_email",
        lambda to_email, subject, text_body, html_body=None: sent_emails.append((to_email, subject)) or (True, "Accepted"),
    )

    # 1. Health & Auth Profile
    assert client.get("/api/health").json()["status"] == "ok"
    prof = client.put("/api/auth/profile", headers=headers, json={"preferred_hospital": "Apollo Hospital", "elderly_mode": True})
    assert prof.status_code == 200 and prof.json()["profile"]["preferred_hospital"] == "Apollo Hospital"

    # 2. Medications
    med = client.post(
        "/api/medications",
        headers=headers,
        json={
            "name": "Amlodipine",
            "tablets_per_dose": 1,
            "dosage_instructions": "After breakfast",
            "scheduled_time": "08:30",
            "frequency": "once_daily",
            "start_date": date.today().isoformat(),
        },
    )
    assert med.status_code == 201

    # 3. Routines, Reminders, Household, Social Events
    assert client.post("/api/routines", headers=headers, json={"title": "Morning Tea", "routine_type": "morning", "scheduled_time": "07:30"}).status_code == 201
    rem_dt = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    assert client.post("/api/reminders", headers=headers, json={"title": "Drink Water", "category": "water", "remind_at": rem_dt}).status_code == 201
    assert client.post("/api/household/tasks", headers=headers, json={"title": "Water plants", "category": "chore"}).status_code == 201
    assert client.post("/api/household/shopping", headers=headers, json={"name": "Apples", "quantity": "1 kg"}).status_code == 201
    ev = client.post(
        "/api/social/events",
        headers=headers,
        json={"title": "Temple Visit", "event_date": (date.today() + timedelta(days=5)).isoformat(), "event_time": "09:00"},
    )
    assert ev.status_code == 201

    # 4. Trusted Contacts (Email-only) & SOS Workflow (no WhatsApp, no Nearby Facilities)
    tc = client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Priya", "email": "priya@example.com", "phone": "+919876543210", "notify_consent": True},
    )
    assert tc.status_code == 201
    sos = client.post(
        "/api/safety/sos",
        headers=headers,
        json={"is_test_mode": False, "latitude": 17.385, "longitude": 78.486, "selected_contact_ids": [tc.json()["id"]]},
    )
    assert sos.status_code == 201
    assert len(sent_emails) == 1
    assert client.get("/api/safety/nearby-facilities?lat=17.385&lon=78.486", headers=headers).status_code == 404

    # 5. Universal Care Journeys across categories (Demo Mode) + Check-in + Task completion
    for cat in ("medical_care", "medication_care", "mental_wellness", "daily_living", "elderly_care", "personal_care", "caregiver_support"):
        cj = client.post(
            "/api/v1/care-journeys",
            headers=headers,
            json={"title": f"{cat} journey", "description": f"Assist with {cat}", "category": cat, "auto_generate_plan": True},
        )
        assert cj.status_code == 201, cj.text
        assert len(cj.json()["tasks"]) >= 3

    # 6. Dashboard summary aggregates everything cleanly
    dash = client.get("/api/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_routine_tasks"] >= 1
    assert dash.json()["upcoming_reminders_count"] >= 1
    assert dash.json()["shopping_items_remaining"] >= 1

    cj_dash = client.get("/api/v1/care-journeys/dashboard", headers=headers)
    assert cj_dash.status_code == 200
    assert cj_dash.json()["total_journeys"] == 7
