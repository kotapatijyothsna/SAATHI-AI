"""Tests for Resend EmailService, sender-domain validation, email-only escalation, and duplicate prevention."""

from datetime import date, datetime, timedelta, timezone

from resend.exceptions import ResendError

from backend.app.config import get_settings
from backend.app.models.companion import SafetyCheckin
from backend.app.models.reminder import Reminder
from backend.app.models.routine import RoutineTask
from backend.app.models.user import User
from backend.app.services import (
    CheckInScheduler,
    DeliveryStatusService,
    EmailService,
    EmergencyEscalationService,
)
from backend.tests.conftest import register_and_auth


class FakeResendEmails:
    sent_payloads = []
    raise_error = None
    return_missing_id = False

    @classmethod
    def send(cls, params):
        if cls.raise_error is not None:
            raise cls.raise_error
        cls.sent_payloads.append(dict(params))
        if cls.return_missing_id:
            return {}
        return {"id": f"re_msg_{len(cls.sent_payloads)}"}


class FakeResendDomains:
    domains_data = []

    @classmethod
    def list(cls):
        return {"object": "list", "data": list(cls.domains_data)}


def test_email_service_missing_credentials_and_consumer_domain_validation(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")

    ok, detail = EmailService.send_email("safe@example.com", "Hello", "Test body")
    assert ok is False
    assert "not configured" in detail.lower()

    # Unverified consumer domain (e.g. gmail.com) must be rejected cleanly before calling API
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key_123")
    monkeypatch.setattr(settings, "EMAIL_FROM", "someone@gmail.com")
    ok_dom, detail_dom = EmailService.send_email("safe@example.com", "Hello", "Test body")
    assert ok_dom is False
    assert "verified custom domain" in detail_dom.lower() or "consumer domain" in detail_dom.lower()


def test_resend_sender_domain_check_and_status_endpoint(client, monkeypatch):
    FakeResendEmails.sent_payloads = []
    FakeResendEmails.raise_error = None
    FakeResendEmails.return_missing_id = False
    FakeResendDomains.domains_data = [{"name": "notify.saathi.app", "status": "verified"}]

    settings = get_settings()
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_secret_test_value_999")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")
    monkeypatch.setattr(EmailService.resend, "Emails", FakeResendEmails)
    monkeypatch.setattr(EmailService.resend, "Domains", FakeResendDomains)

    headers = register_and_auth(client, "emailuser@example.com", name="Kiran")

    # Status must never expose RESEND_API_KEY
    st = client.get("/api/notifications/email-status", headers=headers)
    assert st.status_code == 200
    body = st.json()
    assert body["email_configured"] is True
    assert body["email_provider"] == "resend"
    assert body["sender_email"] == "SAATHI AI <onboarding@resend.dev>"
    assert body["sender_domain_mode"] == "onboarding_test"
    assert "re_secret_test_value_999" not in st.text

    # Send test email to safe test recipient
    res = client.post(
        "/api/notifications/test-email",
        headers=headers,
        json={"recipient_email": "delivered@resend.dev", "recipient_name": "Safe Test"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["delivery_state"] == "delivered"
    assert "re_msg_1" in data["message"]
    assert len(FakeResendEmails.sent_payloads) == 1
    assert FakeResendEmails.sent_payloads[0]["from"] == "SAATHI AI <onboarding@resend.dev>"
    assert FakeResendEmails.sent_payloads[0]["to"] == ["delivered@resend.dev"]

    # If Resend raises ResendError (e.g. unverified domain/recipient rule), report failed & real error
    FakeResendEmails.raise_error = ResendError(
        code=403,
        error_type="validation_error",
        message="You can only send testing emails to your own email address.",
        suggested_action="Verify a domain at resend.com/domains.",
    )
    fail_res = client.post(
        "/api/notifications/test-email",
        headers=headers,
        json={"recipient_email": "external@example.com"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["success"] is False
    assert fail_res.json()["delivery_state"] == "failed"
    assert "verify a domain" in fail_res.json()["message"].lower()
    FakeResendEmails.raise_error = None

    # Verify custom domain helper checks Resend Domains.list()
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <alerts@notify.saathi.app>")
    dom_ok, dom_msg = EmailService.verify_sender_domain_with_resend()
    assert dom_ok is True
    assert "verified" in dom_msg.lower()

    # Disable & re-enable email notifications
    off = client.patch("/api/notifications/settings", headers=headers, json={"notifications_enabled": False})
    assert off.status_code == 200
    assert off.json()["notifications_enabled"] is False


def test_appointment_and_routine_emails_prevent_duplicates(client, test_db_session, monkeypatch):
    FakeResendEmails.sent_payloads = []
    FakeResendEmails.raise_error = None
    settings = get_settings()
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key_123")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")
    monkeypatch.setattr(EmailService.resend, "Emails", FakeResendEmails)

    register_and_auth(client, "appt@example.com", name="Meera")
    user = test_db_session.query(User).filter(User.email == "appt@example.com").first()

    rem = Reminder(
        user_id=user.id,
        title="Cardiology follow-up",
        category="appointment",
        remind_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    test_db_session.add(rem)
    test_db_session.commit()
    test_db_session.refresh(rem)

    d1 = EmailService.send_reminder_email(test_db_session, user, rem)
    d2 = EmailService.send_reminder_email(test_db_session, user, rem)
    assert d1 is not None and d1.delivery_state == "delivered"
    assert d2 is None
    assert len(FakeResendEmails.sent_payloads) == 1

    task = RoutineTask(
        user_id=user.id,
        title="Morning walk",
        routine_type="morning",
        scheduled_time="06:30",
        is_recurring=True,
    )
    test_db_session.add(task)
    test_db_session.commit()
    test_db_session.refresh(task)

    today_key = date.today().isoformat()
    rt1 = EmailService.send_routine_reminder_email(test_db_session, user, task, date_key=today_key)
    rt2 = EmailService.send_routine_reminder_email(test_db_session, user, task, date_key=today_key)
    assert rt1 is not None and rt1.delivery_state == "delivered"
    assert rt2 is None
    assert len(FakeResendEmails.sent_payloads) == 2


def test_escalation_emails_only_consented_contacts_and_prevents_duplicates(client, test_db_session, monkeypatch):
    FakeResendEmails.sent_payloads = []
    FakeResendEmails.raise_error = None
    settings = get_settings()
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_key_123")
    monkeypatch.setattr(settings, "EMAIL_FROM", "SAATHI AI <onboarding@resend.dev>")
    monkeypatch.setattr(EmailService.resend, "Emails", FakeResendEmails)

    headers = register_and_auth(client, "escalate@example.com", name="Suresh")
    client.put("/api/safety/settings", headers=headers, json={"emergency_escalation_enabled": True})

    # Contact 1: Consented WITH email
    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Anitha", "email": "anitha@example.com", "phone": "+919999999999", "notify_consent": True},
    )
    # Contact 2: Consented WITHOUT email (must fail cleanly, never use phone/SMS)
    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Ramesh", "phone": "+918888888888", "notify_consent": True},
    )
    # Contact 3: NOT consented WITH email (must NEVER be emailed)
    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Secret", "email": "noconsent@example.com", "notify_consent": False},
    )

    user = test_db_session.query(User).filter(User.email == "escalate@example.com").first()
    chk = SafetyCheckin(
        user_id=user.id,
        label="Evening Check-in",
        scheduled_at=datetime.now(timezone.utc) - timedelta(minutes=30),
        grace_period_minutes=15,
        status="missed",
        is_test_mode=False,
    )
    test_db_session.add(chk)
    test_db_session.commit()
    test_db_session.refresh(chk)

    monkeypatch.setattr(CheckInScheduler, "SessionLocal", lambda: test_db_session)
    monkeypatch.setattr(test_db_session, "close", lambda: None)

    # Call twice -> second call must be deduplicated
    CheckInScheduler.handle_missed_checkin_escalation(chk.id)
    CheckInScheduler.handle_missed_checkin_escalation(chk.id)

    assert len(FakeResendEmails.sent_payloads) == 1
    assert FakeResendEmails.sent_payloads[0]["to"] == ["anitha@example.com"]

    deliveries = DeliveryStatusService.list_delivery_statuses(test_db_session, user.id)
    assert all(d.channel in ("email", "in_app") for d in deliveries)
    anitha_del = next(d for d in deliveries if d.contact_name == "Anitha")
    ramesh_del = next(d for d in deliveries if d.contact_name == "Ramesh")
    assert anitha_del.delivery_state == "delivered"
    assert ramesh_del.delivery_state == "failed"
    assert not any(d.contact_name == "Secret" for d in deliveries)

    extra = EmergencyEscalationService.dispatch_to_consented_contacts(
        test_db_session,
        user.id,
        "Duplicate check",
        "Should be skipped",
        is_test_mode=False,
        checkin_id=chk.id,
    )
    assert extra == []
