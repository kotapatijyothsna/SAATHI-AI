"""Tests for Universal AI Care Journey APIs, Gemini orchestration, reminder sync, and WhatsApp/Nearby removal."""

from datetime import date, timedelta

from agents.schemas.agent_schemas import (
    CareJourneyAdjustmentOutput,
    CareJourneyAIPlan,
    CareJourneyPlannedTask,
    CareJourneySummaryOutput,
)
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client
from backend.app.config import get_settings
from backend.app.services import EmailService
from backend.tests.conftest import register_and_auth


def test_categories_include_all_seven_and_allow_custom_category(client):
    headers = register_and_auth(client, "cj-cats@example.com")
    resp = client.get("/api/v1/care-journeys/categories", headers=headers)
    assert resp.status_code == 200, resp.text
    slugs = {c["slug"] for c in resp.json()}
    assert {
        "medical_care",
        "medication_care",
        "mental_wellness",
        "daily_living",
        "elderly_care",
        "personal_care",
        "caregiver_support",
    } <= slugs

    custom = client.post(
        "/api/v1/care-journeys/categories",
        headers=headers,
        json={
            "slug": "vision_care",
            "name": "Vision Care",
            "description": "Eye exercises and checkup tracking.",
            "icon": "Sparkles",
            "color": "teal",
            "recommended_agents": ["health_reminder"],
        },
    )
    assert custom.status_code == 201, custom.text
    assert custom.json()["slug"] == "vision_care"


def test_care_journey_crud_isolation_idempotency_and_demo_mode(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(gemini_client, "_api_key", "")
    h1 = register_and_auth(client, "cj-user1@example.com", name="Asha")
    h2 = register_and_auth(client, "cj-user2@example.com", name="Other User")

    start = date.today().isoformat()
    end = (date.today() + timedelta(days=14)).isoformat()

    # Invalid date range rejected
    bad = client.post(
        "/api/v1/care-journeys",
        headers=h1,
        json={
            "title": "Bad Dates",
            "description": "Should fail validation",
            "category": "mental_wellness",
            "start_date": end,
            "end_date": start,
        },
    )
    assert bad.status_code == 422

    payload = {
        "title": "Stress Relief Plan",
        "description": "I want to improve my mental wellness and reduce daily stress.",
        "category": "mental_wellness",
        "start_date": start,
        "end_date": end,
        "idempotency_key": "idem-stress-1",
    }
    created = client.post("/api/v1/care-journeys", headers=h1, json=payload)
    assert created.status_code == 201, created.text
    jid = created.json()["id"]

    # Idempotency retry returns same record without duplicating
    dup = client.post("/api/v1/care-journeys", headers=h1, json=payload)
    assert dup.status_code == 201
    assert dup.json()["id"] == jid
    assert len(client.get("/api/v1/care-journeys", headers=h1).json()) == 1

    # Strict user isolation
    assert client.get(f"/api/v1/care-journeys/{jid}", headers=h2).status_code == 404
    assert client.put(f"/api/v1/care-journeys/{jid}", headers=h2, json={"title": "Hack"}).status_code == 404
    assert client.delete(f"/api/v1/care-journeys/{jid}", headers=h2).status_code == 404

    # Generate starter plan in Demo Mode (Gemini not configured in test env)
    gen = client.post(f"/api/v1/care-journeys/{jid}/generate-plan", headers=h1, json={"allow_demo_fallback": True})
    assert gen.status_code == 200, gen.text
    gdata = gen.json()
    assert gdata["ai_generated"] is False
    assert gdata["generation_source"] == "demo_template"
    assert len(gdata["journey"]["tasks"]) >= 3
    assert len(gdata["journey"]["reminders"]) >= 1

    # Linked reminders appear in SAATHI's existing reminder system
    rems = client.get("/api/reminders", headers=h1).json()
    assert len(rems) >= 1

    # Pause, resume, edit, delete
    paused = client.put(f"/api/v1/care-journeys/{jid}", headers=h1, json={"status": "paused"})
    assert paused.status_code == 200 and paused.json()["status"] == "paused"
    resumed = client.put(f"/api/v1/care-journeys/{jid}", headers=h1, json={"status": "active"})
    assert resumed.status_code == 200 and resumed.json()["status"] == "active"

    # Dashboard metrics
    dash = client.get("/api/v1/care-journeys/dashboard", headers=h1).json()
    assert dash["total_journeys"] == 1
    assert dash["active_journeys"] == 1
    assert dash["pending_tasks"] >= 3

    del_resp = client.delete(f"/api/v1/care-journeys/{jid}", headers=h1)
    assert del_resp.status_code == 204
    assert client.get("/api/v1/care-journeys", headers=h1).json() == []


def test_gemini_plan_generation_error_handling_task_completion_and_checkins(client, monkeypatch):
    headers = register_and_auth(client, "cj-gemini@example.com", name="Ramesh")
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "fake-gemini-key")
    monkeypatch.setattr(gemini_client, "_api_key", "fake-gemini-key")

    created = client.post(
        "/api/v1/care-journeys",
        headers=headers,
        json={
            "title": "Father's Daily Care",
            "description": "My father needs assistance managing his daily routine, medicines and hospital appointments.",
            "category": "elderly_care",
            "reminder_preferences": {
                "enabled": True,
                "preferred_time": "08:00",
                "frequency": "daily",
                "escalate_missed_medication": True,
            },
        },
    )
    assert created.status_code == 201
    jid = created.json()["id"]

    # 1. If Gemini fails when configured, endpoint MUST return error and NOT fake success
    def fail_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        raise RuntimeError("Upstream Gemini quota error")

    monkeypatch.setattr(GeminiClientWrapper, "generate_structured", fail_structured)
    err_resp = client.post(f"/api/v1/care-journeys/{jid}/generate-plan", headers=headers)
    assert err_resp.status_code == 502
    assert "gemini" in err_resp.json()["detail"].lower()

    # 2. Successful Gemini structured generation across multi-agent elderly_care
    def ok_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        if response_schema is CareJourneyAIPlan:
            return CareJourneyAIPlan(
                plan_title="Father's Coordinated Care Plan",
                overview="Daily medicine, breakfast, check-in, activity, and appointment plan.",
                goals=["Keep daily medicines on schedule", "Prepare for upcoming doctor visits"],
                daily_schedule=["08:00 Morning medicine", "08:30 Breakfast", "11:00 Health check-in"],
                tasks=[
                    CareJourneyPlannedTask(
                        title="Morning medicine reminder",
                        description="Take prescribed morning tablets with water.",
                        task_category="medication",
                        priority="high",
                        frequency="daily",
                        reminder_time="08:00",
                        reminder_enabled=True,
                    ),
                    CareJourneyPlannedTask(
                        title="Daily health check-in",
                        description="Check comfort and hydration.",
                        task_category="checkin",
                        priority="medium",
                        frequency="daily",
                        reminder_time="11:00",
                        reminder_enabled=True,
                    ),
                ],
                recommendations=["Share weekly updates with family."],
                weekly_focus="Consistency with morning schedule.",
            )
        if response_schema is CareJourneyAdjustmentOutput:
            return CareJourneyAdjustmentOutput(
                recommendation="Keep evening walks shorter at 10 minutes while energy is low.",
                encouragement="You are doing great keeping up with mornings!",
                suggested_tasks=[],
            )
        if response_schema is CareJourneySummaryOutput:
            return CareJourneySummaryOutput(
                summary="Good steady progress with 1 of 2 tasks completed.",
                highlights=["Completed Morning medicine reminder"],
                recommendations=["Complete today's health check-in."],
                next_steps=["Daily health check-in"],
            )
        raise AssertionError(f"Unexpected schema {response_schema}")

    monkeypatch.setattr(GeminiClientWrapper, "generate_structured", ok_structured)
    ok_resp = client.post(f"/api/v1/care-journeys/{jid}/generate-plan", headers=headers)
    assert ok_resp.status_code == 200, ok_resp.text
    odata = ok_resp.json()
    assert odata["ai_generated"] is True
    assert odata["generation_source"] == "gemini"
    assert set(odata["agents_used"]) >= {"health_reminder", "routine", "safety", "social_connection"}
    tasks = odata["journey"]["tasks"]
    assert len(tasks) == 2

    # Completing task updates journey progress & completes linked SAATHI reminder
    t0 = tasks[0]
    upd = client.patch(
        f"/api/v1/care-journeys/{jid}/tasks/{t0['id']}",
        headers=headers,
        json={"is_completed": True},
    )
    assert upd.status_code == 200
    assert upd.json()["is_completed"] is True

    prog = client.get(f"/api/v1/care-journeys/{jid}/progress", headers=headers).json()
    assert prog["progress_percentage"] == 50.0
    assert prog["completed_tasks"] == 1
    assert prog["pending_tasks"] == 1

    # Daily check-in triggers AI adaptive feedback
    chk = client.post(
        f"/api/v1/care-journeys/{jid}/check-ins",
        headers=headers,
        json={"mood_score": 3, "energy_level": 2, "status_label": "stressed", "feedback": "Tired after lunch"},
    )
    assert chk.status_code == 201, chk.text
    assert "10 minutes" in chk.json()["ai_response"]

    # AI Summary endpoint
    summ = client.get(f"/api/v1/care-journeys/{jid}/summary?refresh=true", headers=headers)
    assert summ.status_code == 200, summ.text
    assert summ.json()["ai_generated"] is True
    assert "Morning medicine reminder" in summ.json()["highlights"][0]


def test_missed_medication_task_escalation_vs_routine_task(client, monkeypatch):
    headers = register_and_auth(client, "cj-medesc@example.com", name="Lakshmi")
    settings = get_settings()
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")

    sent = []
    monkeypatch.setattr(
        EmailService,
        "send_email",
        lambda to_email, subject, text_body, html_body=None: sent.append((to_email, subject)) or (True, "ok"),
    )

    # Consented trusted contact
    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Priya", "email": "priya@example.com", "notify_consent": True},
    )

    j = client.post(
        "/api/v1/care-journeys",
        headers=headers,
        json={
            "title": "Medication Adherence",
            "description": "Morning BP tablet schedule",
            "category": "medication_care",
            "reminder_preferences": {
                "enabled": True,
                "preferred_time": "08:00",
                "frequency": "daily",
                "escalate_missed_medication": True,
            },
        },
    ).json()

    med_task = client.post(
        f"/api/v1/care-journeys/{j['id']}/tasks",
        headers=headers,
        json={
            "title": "Morning Tablet",
            "task_category": "medication",
            "priority": "high",
            "frequency": "daily",
            "reminder_enabled": True,
            "reminder_time": "08:00",
            "escalate_on_miss": True,
        },
    ).json()

    walk_task = client.post(
        f"/api/v1/care-journeys/{j['id']}/tasks",
        headers=headers,
        json={
            "title": "Evening Walk",
            "task_category": "exercise",
            "priority": "low",
            "frequency": "daily",
            "reminder_enabled": False,
        },
    ).json()

    # Non-medication missed task must NOT trigger trusted-contact alert
    client.patch(f"/api/v1/care-journeys/{j['id']}/tasks/{walk_task['id']}", headers=headers, json={"status": "missed"})
    assert len(sent) == 0

    # Medication missed task WITH consent & config triggers non-SOS adherence email
    client.patch(f"/api/v1/care-journeys/{j['id']}/tasks/{med_task['id']}", headers=headers, json={"status": "missed"})
    assert len(sent) == 1
    assert sent[0][0] == "priya@example.com"
    assert "Missed Medication Notice" in sent[0][1]
    # Ensure no SOS EmergencyEvent was created
    assert client.get("/api/safety/sos", headers=headers).json() == []


def test_whatsapp_and_nearby_completely_absent_from_api(client):
    headers = register_and_auth(client, "cj-clean@example.com")
    health = client.get("/api/health").json()
    assert "whatsapp_configured" not in health

    email_status = client.get("/api/notifications/email-status", headers=headers).json()
    assert "whatsapp_configured" not in email_status

    prefs = client.get("/api/notifications/preferences", headers=headers).json()
    assert "whatsapp_enabled" not in prefs
