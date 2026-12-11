"""Tests for high-speed AI streaming, VoiceAgent, Medications, SOS GPS+WhatsApp+Nearby, Social Events, Prefs & Memory removal."""

from agents.main_agent import needs_specialist_routing
from agents.tools.gemini_client import GeminiClientWrapper, gemini_client
from backend.app.config import get_settings
from backend.app.models.companion import EventReminder
from backend.app.services import (
    NearbyPlacesService,
    WhatsAppService,
    chat_service,
    social_service,
)
from backend.tests.conftest import register_and_auth


def test_memory_endpoints_completely_removed(client):
    headers = register_and_auth(client, "nomem@example.com")
    assert client.get("/api/memory", headers=headers).status_code == 404
    assert client.post("/api/memory", headers=headers, json={"key": "a", "value": "b"}).status_code == 404
    me = client.get("/api/auth/me", headers=headers).json()
    assert "memory_consent" not in (me.get("profile") or {})


def test_ai_fast_routing_client_reuse_timeout_streaming_and_dedup(client, monkeypatch):
    # Simple general query does NOT invoke specialist orchestrator
    assert needs_specialist_routing("What is a healthy evening snack?") is False
    assert needs_specialist_routing("Remind me to drink water at 8 PM") is True

    # refresh_config must preserve client/resolved model when config values have not changed
    wrapper = GeminiClientWrapper(api_key="key-one", model_name="auto")
    wrapper._client = object()
    wrapper._resolved_model = "gemini-3.5-flash-lite"
    wrapper.refresh_config(api_key="key-one", model_name="auto")
    assert wrapper._resolved_model == "gemini-3.5-flash-lite"
    wrapper.refresh_config(api_key="key-two", model_name="auto")
    assert wrapper._resolved_model is None

    # Streaming SSE direct response works progressively without orchestrator
    headers = register_and_auth(client, "stream@example.com")
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-fake-key")
    monkeypatch.setattr(gemini_client, "_api_key", "test-fake-key")

    async def fake_stream(self, system_prompt, user_prompt, temperature=0.4, max_output_tokens=600, timeout_sec=25.0):
        yield "Hello "
        yield "from "
        yield "SAATHI AI!"

    monkeypatch.setattr(GeminiClientWrapper, "stream_text_async", fake_stream)
    stream_resp = client.post("/api/chat/stream", headers=headers, json={"message": "Say hello cleanly"})
    assert stream_resp.status_code == 200
    body = stream_resp.text
    assert '"type": "token"' in body
    assert '"type": "done"' in body
    assert "Hello from SAATHI AI!" in body

    # Timeout returns clean error notice without crashing
    async def timeout_stream(self, *args, **kwargs):
        raise TimeoutError("AI streaming timed out after 25 seconds.")
        yield ""

    monkeypatch.setattr(GeminiClientWrapper, "stream_text_async", timeout_stream)
    to_resp = client.post("/api/chat/stream", headers=headers, json={"message": "Explain tides"})
    assert to_resp.status_code == 200
    assert "timed out" in to_resp.text.lower()

    # Duplicate inflight guard rejects concurrent identical message cleanly (409)
    guard_key = (999999, "duplicate test")
    chat_service._INFLIGHT_REQUESTS.add(guard_key)
    try:
        try:
            chat_service._acquire_inflight_guard(999999, "duplicate test")
            raise AssertionError("Expected 409 HTTPException")
        except Exception as exc:
            assert getattr(exc, "status_code", None) == 409
    finally:
        chat_service._release_inflight_guard(guard_key)


def test_separate_voice_agent_en_te_independent_of_chat_history(client, monkeypatch):
    headers = register_and_auth(client, "voiceagent@example.com")
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-voice-key")

    async def fake_generate_async(self, system_prompt, user_prompt, temperature=0.4, max_output_tokens=600, timeout_sec=22.0):
        if "Response language: te" in user_prompt:
            return "నమస్కారం, నేను మీకు సహాయం చేయడానికి సిద్ధంగా ఉన్నాను."
        return "Hello! I am ready to help you right away."

    monkeypatch.setattr(GeminiClientWrapper, "generate_text_async", fake_generate_async)

    en_res = client.post(
        "/api/voice/assist",
        headers=headers,
        json={"transcript": "Good morning", "language": "en", "history": []},
    )
    assert en_res.status_code == 200
    assert en_res.json()["response_language"] == "en"
    assert "ready to help" in en_res.json()["reply"].lower()

    te_res = client.post(
        "/api/voice/assist",
        headers=headers,
        json={"transcript": "శుభోదయం", "language": "te", "history": []},
    )
    assert te_res.status_code == 200
    assert te_res.json()["response_language"] == "te"
    assert "నమస్కారం" in te_res.json()["reply"]

    # Crucial requirement: Voice Assistant does NOT pollute normal AI Companion chat history
    assert client.get("/api/chat/history", headers=headers).json() == []


def test_medications_crud_tablets_completion_and_safety_notice(client):
    headers = register_and_auth(client, "meds@example.com")

    created = client.post(
        "/api/medications",
        headers=headers,
        json={
            "name": "Medicine A",
            "tablets_per_dose": 2,
            "dosage_instructions": "Take with breakfast per healthcare professional.",
            "scheduled_time": "08:00",
            "frequency": "once_daily",
            "start_date": "2026-12-11",
            "notes": "Keep water nearby",
        },
    )
    assert created.status_code == 201
    med_id = created.json()["id"]
    assert created.json()["tablets_per_dose"] == 2
    assert "never prescribes" in created.json()["safety_notice"].lower() or "never recommends" in created.json()["safety_notice"].lower() or "as entered" in created.json()["safety_notice"].lower() or "no medical advice" in created.json()["safety_notice"].lower().replace("does not give medical advice", "no medical advice")

    # Upcoming medication reminder preserves exact user-entered tablet count
    upcoming = client.get("/api/medications/reminders?status=upcoming", headers=headers).json()
    assert len(upcoming) >= 1
    assert upcoming[0]["tablets_per_dose"] == 2
    rem_id = upcoming[0]["id"]

    # Completing marks history and schedules next dose
    done = client.patch(f"/api/medications/reminders/{rem_id}/complete", headers=headers)
    assert done.status_code == 200
    assert done.json()["status"] == "completed"

    # Editing dosage triggers clear healthcare professional safety reminder
    upd = client.put(
        f"/api/medications/{med_id}",
        headers=headers,
        json={"tablets_per_dose": 1, "dosage_instructions": "Doctor updated to 1 tablet"},
    )
    assert upd.status_code == 200
    assert upd.json()["tablets_per_dose"] == 1
    assert "healthcare professional" in (upd.json()["safety_notice"] or "").lower()

    # Delete medication cleans up
    del_resp = client.delete(f"/api/medications/{med_id}", headers=headers)
    assert del_resp.status_code == 204
    assert client.get("/api/medications", headers=headers).json() == []


def test_sos_gps_email_whatsapp_nearby_and_duplicate_prevention(client, monkeypatch):
    headers = register_and_auth(client, "sosfull@example.com", name="Lakshmi Devi")

    # Configure mock Resend + WhatsApp credentials
    from backend.app.services import EmailService
    settings = get_settings()
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_sos_key")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")
    monkeypatch.setattr(settings, "WHATSAPP_ACCESS_TOKEN", "wa_test_token")
    monkeypatch.setattr(settings, "WHATSAPP_PHONE_NUMBER_ID", "1234567890")

    sent_emails = []
    sent_whatsapp = []
    monkeypatch.setattr(
        EmailService,
        "send_email",
        lambda to_email, subject, text_body, html_body=None: (
            sent_emails.append({"to": to_email, "subject": subject, "body": text_body}) or (True, "Accepted (id: em_1)")
        ),
    )
    monkeypatch.setattr(
        WhatsAppService,
        "send_whatsapp_sos",
        lambda **kw: (sent_whatsapp.append(kw) or (True, "Accepted by WhatsApp Cloud API (id: wamid_1)")),
    )

    # Create trusted contact with both email & WhatsApp enabled, then verify
    c_resp = client.post(
        "/api/safety/contacts",
        headers=headers,
        json={
            "name": "Priya",
            "relationship_label": "Daughter",
            "email": "priya@example.com",
            "phone": "+919876543210",
            "preferred_channels": "both",
            "notify_consent": True,
            "is_primary": True,
        },
    )
    assert c_resp.status_code == 201
    cid = c_resp.json()["id"]
    ver = client.post(f"/api/safety/contacts/{cid}/verify", headers=headers)
    assert ver.status_code == 200
    assert ver.json()["email_verified"] is True
    assert ver.json()["phone_verified"] is True

    # Trigger confirmed live SOS with GPS
    sos = client.post(
        "/api/safety/sos",
        headers=headers,
        json={
            "is_test_mode": False,
            "notes": "Need immediate help",
            "latitude": 17.385044,
            "longitude": 78.486671,
            "selected_contact_ids": [cid],
        },
    )
    assert sos.status_code == 201
    ev = sos.json()
    assert "maps.google.com/?q=17.385044,78.486671" in ev["maps_url"]
    assert len(ev["deliveries"]) == 2
    channels = {d["channel"]: d["delivery_state"] for d in ev["deliveries"]}
    assert channels == {"email": "delivered", "whatsapp": "delivered"}
    assert "SAATHI AI SOS Alert" in sent_emails[0]["body"]
    assert "17.385044" in sent_emails[0]["body"]
    assert len(sent_whatsapp) == 1

    # Immediate duplicate SOS click must be blocked (409)
    dup = client.post(
        "/api/safety/sos",
        headers=headers,
        json={"is_test_mode": False, "latitude": 17.385044, "longitude": 78.486671},
    )
    assert dup.status_code == 409

    # Nearby emergency facilities endpoint
    async def fake_overpass(lat, lon, radius_meters, category):
        return (
            [
                {
                    "name": "City General Hospital",
                    "category": "hospital",
                    "address": "MG Road, Hyderabad",
                    "distance_meters": 650,
                    "distance_km": 0.65,
                    "phone": "+914012345678",
                    "latitude": 17.39,
                    "longitude": 78.49,
                    "directions_url": "https://www.google.com/maps/dir/?api=1&origin=17.385044,78.486671&destination=17.390000,78.490000",
                    "source": "OpenStreetMap Overpass (Verified POI)",
                }
            ],
            None,
        )

    monkeypatch.setattr(NearbyPlacesService, "_query_overpass", fake_overpass)
    monkeypatch.setattr(settings, "GOOGLE_PLACES_API_KEY", "")
    fac_res = client.get("/api/safety/nearby-facilities?lat=17.385044&lon=78.486671", headers=headers)
    assert fac_res.status_code == 200
    assert fac_res.json()["facilities"][0]["name"] == "City General Hospital"


def test_social_events_day_before_timezone_and_sound_preferences(client, test_db_session, monkeypatch):
    headers = register_and_auth(client, "events@example.com")
    # Default profile timezone is Asia/Kolkata (+05:30)
    ev_resp = client.post(
        "/api/social/events",
        headers=headers,
        json={
            "title": "Family Meeting",
            "description": "Yearly catch-up",
            "event_date": "2027-12-15",
            "event_time": "17:00",
            "location_or_link": "Living Room",
            "attendance_status": "attending",
            "reminder_at_event_time": True,
        },
    )
    assert ev_resp.status_code == 201
    ev_data = ev_resp.json()
    rems = {r["reminder_type"]: r for r in ev_data["event_reminders"]}
    assert "day_before" in rems
    assert "at_event_time" in rems
    # Dec 14 17:00 IST == Dec 14 11:30 UTC
    assert rems["day_before"]["scheduled_at"].startswith("2027-12-14T11:30:00")

    # Verify firing prevents duplicates
    er_id = rems["day_before"]["id"]
    monkeypatch.setattr(social_service, "SessionLocal", lambda: test_db_session)
    monkeypatch.setattr(test_db_session, "close", lambda: None)
    social_service._fire_social_event_reminder_job(er_id)
    social_service._fire_social_event_reminder_job(er_id)
    row = test_db_session.query(EventReminder).filter(EventReminder.id == er_id).first()
    assert row.sent is True

    # Attendance update to not_attending cancels pending reminders
    att = client.patch(
        f"/api/social/events/{ev_data['id']}/attendance",
        headers=headers,
        json={"attendance_status": "not_attending"},
    )
    assert att.status_code == 200
    assert att.json()["attendance_status"] == "not_attending"
    assert att.json()["event_reminders"] == []

    # Notification preferences (sound enable/disable + volume)
    p0 = client.get("/api/notifications/preferences", headers=headers)
    assert p0.status_code == 200
    assert p0.json()["sound_enabled"] is True

    p1 = client.put(
        "/api/notifications/preferences",
        headers=headers,
        json={"sound_enabled": False, "sound_volume": 0.35},
    )
    assert p1.status_code == 200
    assert p1.json()["sound_enabled"] is False
    assert p1.json()["sound_volume"] == 0.35
