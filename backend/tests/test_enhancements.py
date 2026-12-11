"""Tests for SAATHI AI enhancements: Accessibility, SOS, Escalation, Delivery Status, and Confirmation."""

from datetime import datetime, timedelta, timezone

from agents.main_agent import MainAgent
from agents.schemas.agent_schemas import MainAgentPlan, SubTaskAssignment
from backend.app.models.companion import SafetyCheckin
from backend.app.models.user import User
from backend.app.services import CheckInScheduler, chat_service
from backend.tests.conftest import register_and_auth
from backend.tests.test_agents import FakeGeminiClient


class FakeConfirmationGemini(FakeGeminiClient):
    def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        if response_schema is MainAgentPlan:
            is_te = any("\u0c00" <= ch <= "\u0c7f" for ch in user_prompt)
            return MainAgentPlan(
                intent_summary="Create water reminder",
                response_language="te" if is_te else "en",
                subtasks=[
                    SubTaskAssignment(agent="health_reminder", instruction="Remind me to drink water at 8 PM")
                ],
            )
        return super().generate_structured(system_prompt, user_prompt, response_schema, temperature)


def test_accessibility_preferences_persist_in_profile(client):
    headers = register_and_auth(client, "elderly@example.com", name="Sita Devi")

    upd = client.put(
        "/api/auth/profile",
        headers=headers,
        json={
            "preferred_language": "te",
            "font_scale": "xlarge",
            "high_contrast": True,
            "captions_enabled": True,
            "speech_rate": 0.8,
            "elderly_mode": True,
            "low_literacy_mode": True,
        },
    )
    assert upd.status_code == 200
    prof = upd.json()["profile"]
    assert prof["preferred_language"] == "te"
    assert prof["font_scale"] == "xlarge"
    assert prof["high_contrast"] is True
    assert prof["speech_rate"] == 0.8
    assert prof["elderly_mode"] is True
    assert prof["low_literacy_mode"] is True

    me = client.get("/api/auth/me", headers=headers).json()
    assert me["profile"]["elderly_mode"] is True
    assert me["profile"]["font_scale"] == "xlarge"


def test_sos_test_mode_cancel_acknowledge_and_delivery_separation(client):
    headers1 = register_and_auth(client, "sos1@example.com", name="Rama Rao")
    headers2 = register_and_auth(client, "sos2@example.com", name="Other User")

    # Add one consented contact and one non-consented contact
    c1 = client.post(
        "/api/safety/contacts",
        headers=headers1,
        json={"name": "Priya (Consented)", "phone": "+919876543210", "notify_consent": True, "is_primary": True},
    )
    c2 = client.post(
        "/api/safety/contacts",
        headers=headers1,
        json={"name": "Ravi (No Consent)", "phone": "+919000000000", "notify_consent": False},
    )
    assert c1.status_code == 201 and c2.status_code == 201

    # Trigger SOS in safe Test Mode
    sos = client.post(
        "/api/safety/sos",
        headers=headers1,
        json={"is_test_mode": True, "notes": "Testing SOS workflow"},
    )
    assert sos.status_code == 201
    ev = sos.json()
    assert ev["is_test_mode"] is True
    assert ev["status"] == "test"
    assert len(ev["deliveries"]) == 1
    assert ev["deliveries"][0]["contact_name"] == "Priya (Consented)"
    assert ev["deliveries"][0]["delivery_state"] == "simulated_test"
    # Delivery is strictly distinct from human acknowledgement
    assert ev["deliveries"][0]["acknowledged"] is False

    # User 2 cannot access or cancel User 1's SOS
    assert client.post(f"/api/safety/sos/{ev['id']}/cancel", headers=headers2).status_code == 404
    assert client.get("/api/safety/delivery-status", headers=headers2).json() == []

    # Cancel active/test SOS
    cancelled = client.post(f"/api/safety/sos/{ev['id']}/cancel", headers=headers1)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Trigger second SOS and record explicit human acknowledgement
    sos2 = client.post("/api/safety/sos", headers=headers1, json={"is_test_mode": True})
    ev2_id = sos2.json()["id"]
    ack = client.post(
        f"/api/safety/sos/{ev2_id}/acknowledge",
        headers=headers1,
        json={"acknowledged_by_name": "Priya"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_by_name"] == "Priya"
    assert ack.json()["deliveries"][0]["acknowledged"] is True


def test_safety_settings_and_missed_checkin_escalation(client, test_db_session, monkeypatch):
    headers = register_and_auth(client, "esc@example.com", name="Mohan")

    # Enable escalation in safety settings
    upd = client.put(
        "/api/safety/settings",
        headers=headers,
        json={
            "emergency_escalation_enabled": True,
            "escalation_delay_minutes": 10,
            "sos_test_mode_default": True,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["emergency_escalation_enabled"] is True

    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Daughter Anu", "notify_consent": True, "is_primary": True},
    )

    user = test_db_session.query(User).filter(User.email == "esc@example.com").first()
    chk = SafetyCheckin(
        user_id=user.id,
        label="Morning Check-in",
        scheduled_at=datetime.now(timezone.utc) - timedelta(minutes=45),
        grace_period_minutes=15,
        status="missed",
        is_test_mode=True,
    )
    test_db_session.add(chk)
    test_db_session.commit()
    test_db_session.refresh(chk)

    monkeypatch.setattr(CheckInScheduler, "SessionLocal", lambda: test_db_session)
    monkeypatch.setattr(test_db_session, "close", lambda: None)

    CheckInScheduler.handle_missed_checkin_escalation(chk.id)

    events = client.get("/api/safety/sos", headers=headers).json()
    assert len(events) == 1
    assert events[0]["trigger_source"] == "missed_checkin_escalation"
    assert "does not prove an emergency" in events[0]["notes"].lower()
    assert events[0]["deliveries"][0]["contact_name"] == "Daughter Anu"
    assert events[0]["deliveries"][0]["acknowledged"] is False


def test_confirmation_system_preview_edit_and_confirm(client, test_db_session):
    headers = register_and_auth(client, "conf@example.com", name="Lakshmi")
    user = test_db_session.query(User).filter(User.email == "conf@example.com").first()

    fake_client = FakeConfirmationGemini(configured=True)
    agent = MainAgent(client=fake_client)

    # Preview in English: must NOT save to DB yet
    preview = chat_service.process_chat_message(
        test_db_session,
        user,
        "Remind me to drink water at 8 PM",
        agent_instance=agent,
        require_confirmation=True,
    )
    assert preview.pending_confirmation is True
    assert preview.executed_actions == []
    assert len(preview.proposed_actions) == 1
    assert "2026-12-11T20:00:00" in preview.proposed_actions[0].confirmation_text
    assert client.get("/api/reminders", headers=headers).json() == []

    # Preview in Telugu repeats details in Telugu
    te_preview = chat_service.process_chat_message(
        test_db_session,
        user,
        "రాత్రి 8 గంటలకు నీళ్లు తాగమని రిమైండర్ పెట్టు",
        agent_instance=agent,
        require_confirmation=True,
    )
    assert te_preview.pending_confirmation is True
    assert te_preview.response_language == "te"
    assert "నిర్ధారించండి" in (te_preview.confirmation_prompt or "")

    # User corrects title and confirms via /api/chat/confirm
    corrected_action = preview.proposed_actions[0].model_dump()
    corrected_action["payload"]["title"] = "Drink warm water (corrected)"

    confirmed = client.post(
        "/api/chat/confirm",
        headers=headers,
        json={
            "original_message": "Remind me to drink water at 8 PM",
            "response_language": "en",
            "actions": [corrected_action],
        },
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["executed_actions"][0]["success"] is True

    saved_reminders = client.get("/api/reminders", headers=headers).json()
    assert len(saved_reminders) == 1
    assert saved_reminders[0]["title"] == "Drink warm water (corrected)"
