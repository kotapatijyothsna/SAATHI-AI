"""SOS alerts are emailed through SMTP (e.g. Gmail) to contacts who have alerts turned on."""

from backend.app.config import get_settings
from backend.app.services import EmailService
from backend.tests.conftest import register_and_auth


class FakeSMTP:
    sent = []
    login_ok = True

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        import smtplib

        if not FakeSMTP.login_ok:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials")

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)
        return {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _smtp_on(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "SMTP_USER", "saathi.sender@gmail.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setattr(EmailService.smtplib, "SMTP", FakeSMTP)
    FakeSMTP.sent = []
    FakeSMTP.login_ok = True


def test_smtp_login_failure_is_reported_honestly(monkeypatch):
    _smtp_on(monkeypatch)
    FakeSMTP.login_ok = False
    ok, detail = EmailService.send_email("friend@example.com", "Hi", "Body")
    assert ok is False
    assert "App Password" in detail


def test_sos_emails_only_contacts_with_alerts_on(client, monkeypatch):
    _smtp_on(monkeypatch)
    headers = register_and_auth(client, "sos-smtp@example.com", name="Sameer")

    status = client.get("/api/notifications/email-status", headers=headers).json()
    assert status["email_configured"] is True and status["email_provider"] == "smtp"
    assert "abcd" not in str(status)

    on = client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Brother", "email": "brother@example.com", "preferred_channels": "email", "notify_consent": True},
    )
    assert on.status_code == 201, on.text
    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Off", "email": "off@example.com", "preferred_channels": "email", "notify_consent": False},
    )

    sos = client.post(
        "/api/safety/sos",
        headers=headers,
        json={"is_test_mode": False, "latitude": 16.52, "longitude": 80.61, "notes": "Need help at home"},
    )
    assert sos.status_code in (200, 201), sos.text
    recipients = [m["To"] for m in FakeSMTP.sent]
    assert recipients == ["brother@example.com"]
    body = FakeSMTP.sent[0].get_body(preferencelist=("plain",)).get_content()
    assert "maps" in body.lower() and "Sameer" in body


def test_practice_sos_sends_real_email_marked_test(client, monkeypatch):
    _smtp_on(monkeypatch)
    headers = register_and_auth(client, "sos-practice@example.com", name="Sameer")
    client.post(
        "/api/safety/contacts",
        headers=headers,
        json={"name": "Brother", "email": "brother@example.com", "preferred_channels": "email", "notify_consent": True},
    )
    sos = client.post("/api/safety/sos", headers=headers, json={"is_test_mode": True, "latitude": 16.5, "longitude": 80.6})
    assert sos.status_code in (200, 201), sos.text
    assert len(FakeSMTP.sent) == 1
    assert FakeSMTP.sent[0]["Subject"].startswith("[TEST]")
    assert "PRACTICE ALERT" in FakeSMTP.sent[0].get_body(preferencelist=("plain",)).get_content()
