"""Phase 2 tests: Voice (EN/TE), Safety check-ins & test mode, Social, and Consent-based Memory."""

import struct
import wave
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from agents.memory_agent import MemoryActionPayload, MemoryAgent, MemoryLLMResponse
from agents.safety_agent import SafetyAgent
from agents.social_connection_agent import (
    SocialActionPayload,
    SocialConnectionAgent,
    SocialLLMResponse,
)
from agents.voice_agent import VoiceAgent
from backend.tests.conftest import register_and_auth


class FakePhase2Gemini:
    def is_configured(self) -> bool:
        return True

    def refresh_config(self, api_key=None, model_name=None):
        pass

    def generate_structured(self, system_prompt, user_prompt, response_schema, temperature=0.2):
        if response_schema is MemoryLLMResponse:
            return MemoryLLMResponse(
                message="Saving preference.",
                actions=[
                    MemoryActionPayload(
                        action_type="save_memory",
                        category="language",
                        key="preferred_language",
                        value="te",
                    )
                ],
            )
        if response_schema is SocialLLMResponse:
            return SocialLLMResponse(
                message="Added call reminder.",
                actions=[
                    SocialActionPayload(
                        action_type="create_social_reminder",
                        contact_name="Amma",
                        occasion_type="call",
                        title="Call Amma",
                        event_date="2026-12-13",
                    )
                ],
            )
        raise AssertionError(f"Unexpected schema {response_schema}")


def test_safety_checkins_test_mode_and_contacts(client):
    headers1 = register_and_auth(client, "safe1@example.com")
    headers2 = register_and_auth(client, "safe2@example.com")

    # Add trusted contact with consent
    tc = client.post(
        "/api/safety/contacts",
        headers=headers1,
        json={
            "name": "Lakshmi Rao",
            "relationship_label": "Mother",
            "email": "lakshmi@example.com",
            "notify_consent": True,
            "is_primary": True,
        },
    )
    assert tc.status_code == 201
    tc_id = tc.json()["id"]
    assert tc.json()["notify_consent"] is True

    # User 2 isolation check
    assert client.get("/api/safety/contacts", headers=headers2).json() == []
    assert client.delete(f"/api/safety/contacts/{tc_id}", headers=headers2).status_code == 404

    # Create test-mode check-in
    sched = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
    chk = client.post(
        "/api/safety/checkins",
        headers=headers1,
        json={
            "label": "Evening Drill",
            "scheduled_at": sched,
            "grace_period_minutes": 15,
            "is_test_mode": True,
        },
    )
    assert chk.status_code == 201
    chk_id = chk.json()["id"]
    assert chk.json()["is_test_mode"] is True

    # Trigger clearly labeled simulated test notification
    sim = client.post(f"/api/safety/checkins/{chk_id}/test-notify", headers=headers1)
    assert sim.status_code == 200

    notifs = client.get("/api/notifications", headers=headers1).json()
    assert any(
        n["is_test"] is True and "simulated test notification" in n["message"].lower()
        for n in notifs
    )

    # Confirm check-in
    conf = client.post(f"/api/safety/checkins/{chk_id}/confirm", headers=headers1)
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"


def test_safety_agent_refuses_emergency_automation():
    agent = SafetyAgent(client=FakePhase2Gemini())
    out = agent.handle("Please detect a fall and call 108 automatically", {})
    assert out.success is True
    assert out.actions == []
    assert "cannot automatically contact emergency services" in out.message.lower()


def test_social_reminders_crud_and_agent(client):
    headers = register_and_auth(client, "social@example.com")
    resp = client.post(
        "/api/social/reminders",
        headers=headers,
        json={
            "contact_name": "Sister Priya",
            "occasion_type": "birthday",
            "title": "Priya's Birthday",
            "event_date": date.today().isoformat(),
            "is_recurring_yearly": True,
        },
    )
    assert resp.status_code == 201
    sid = resp.json()["id"]

    toggled = client.patch(f"/api/social/reminders/{sid}/complete", headers=headers)
    assert toggled.status_code == 200
    assert toggled.json()["is_completed"] is True

    agent = SocialConnectionAgent(client=FakePhase2Gemini())
    out = agent.handle("Remind me to call Amma on Sunday", {})
    assert out.success is True
    assert len(out.actions) == 1
    assert out.actions[0].action_type == "create_social_reminder"


def test_memory_consent_crud_and_agent_guardrails(client):
    headers = register_and_auth(client, "mem@example.com")

    # Consent starts disabled -> creating memory returns 403
    blocked = client.post(
        "/api/memory",
        headers=headers,
        json={"category": "preference", "key": "wake_time", "value": "06:30"},
    )
    assert blocked.status_code == 403

    # MemoryAgent also blocks saving when consent is disabled
    mem_agent = MemoryAgent(client=FakePhase2Gemini())
    agent_out = mem_agent.handle("Remember I prefer Telugu", {"memory_consent": False, "memories": []})
    assert agent_out.actions == []
    assert "consent is currently turned off" in agent_out.message.lower()

    # Enable consent -> create, edit, delete memory
    c_upd = client.patch("/api/memory/consent", headers=headers, json={"memory_consent": True})
    assert c_upd.status_code == 200
    assert c_upd.json()["memory_consent"] is True

    created = client.post(
        "/api/memory",
        headers=headers,
        json={"category": "language", "key": "preferred_language", "value": "te"},
    )
    assert created.status_code == 201
    mid = created.json()["id"]

    edited = client.put(
        f"/api/memory/{mid}",
        headers=headers,
        json={"value": "te (Telugu & English)"},
    )
    assert edited.status_code == 200
    assert "Telugu" in edited.json()["value"]

    deleted = client.delete(f"/api/memory/{mid}", headers=headers)
    assert deleted.status_code == 204
    assert client.get("/api/memory", headers=headers).json()["memories"] == []


def test_voice_validation_multilingual_and_fallback(client, monkeypatch, tmp_path):
    headers = register_and_auth(client, "voice@example.com")

    status_resp = client.get("/api/voice/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["whisper_model"] == "small"
    assert status_resp.json()["whisper_device"] == "cpu"
    assert status_resp.json()["whisper_compute_type"] == "int8"

    # Reject empty audio and invalid extensions
    bad_ext = client.post(
        "/api/voice/transcribe",
        headers=headers,
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    empty_audio = client.post(
        "/api/voice/transcribe",
        headers=headers,
        files={"file": ("empty.webm", b"", "audio/webm")},
    )
    assert empty_audio.status_code == 400

    # Mock WhisperModel to test English, Telugu, and failed transcription fallback deterministically
    calls = []

    class FakeWhisperModel:
        def transcribe(self, path, language=None, beam_size=3, vad_filter=True, task="transcribe"):
            calls.append(language)
            if language == "te":
                return (
                    [SimpleNamespace(text="రాత్రి ఎనిమిది గంటలకు మంచినీళ్లు తాగమని రిమైండర్ పెట్టు")],
                    SimpleNamespace(language="te", language_probability=0.96, duration=2.4),
                )
            if "silent" in path or language == "fail":
                return ([], SimpleNamespace(language="en", language_probability=0.1, duration=0.5))
            return (
                [SimpleNamespace(text="Create a reminder for 8 PM")],
                SimpleNamespace(language="en", language_probability=0.99, duration=1.8),
            )

    monkeypatch.setattr(VoiceAgent, "get_model", classmethod(lambda cls, *a, **kw: FakeWhisperModel()))

    wav_path = tmp_path / "sample.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<100h", *([0] * 100)))
    wav_bytes = wav_path.read_bytes()

    # English transcription
    en_resp = client.post(
        "/api/voice/transcribe",
        headers=headers,
        data={"language": "en"},
        files={"file": ("english.wav", wav_bytes, "audio/wav")},
    )
    assert en_resp.status_code == 200
    assert en_resp.json()["success"] is True
    assert en_resp.json()["detected_language"] == "en"
    assert "reminder" in en_resp.json()["text"].lower()

    # Telugu transcription (must not force English!)
    te_resp = client.post(
        "/api/voice/transcribe",
        headers=headers,
        data={"language": "te"},
        files={"file": ("telugu.wav", wav_bytes, "audio/wav")},
    )
    assert te_resp.status_code == 200
    assert te_resp.json()["success"] is True
    assert te_resp.json()["detected_language"] == "te"
    assert "రిమైండర్" in te_resp.json()["text"]

    # Auto mode must pass language=None (never force English!)
    auto_resp = client.post(
        "/api/voice/transcribe",
        headers=headers,
        data={"language": "auto"},
        files={"file": ("auto.wav", wav_bytes, "audio/wav")},
    )
    assert auto_resp.status_code == 200
    assert None in calls

    # Failed transcription fallback when no speech recognized
    agent = VoiceAgent()
    silent_path = tmp_path / "silent.wav"
    silent_path.write_bytes(wav_bytes)
    fail_res = agent.transcribe_file(str(silent_path), language_hint="auto")
    assert fail_res.success is False
    assert "no speech" in (fail_res.error or "").lower()
