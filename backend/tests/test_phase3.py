"""Phase 3 tests: security headers, PostgreSQL URL normalization, Alembic, scheduler sync, and production config."""

import subprocess
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, inspect

from backend.app.config import Settings
from backend.app.database import normalize_database_url
from backend.app.models.reminder import Reminder
from backend.app.models.user import User
from backend.app.services import scheduler_service
from backend.tests.conftest import register_and_auth


def test_security_headers_and_health_db_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["phase"] == "phase_3"
    assert data["database"] == "connected"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "microphone=(self)" in resp.headers.get("Permissions-Policy", "")


def test_database_url_normalization_for_postgresql():
    assert (
        normalize_database_url("postgres://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@host:5432/db")
        == "postgresql+psycopg://u:p@host:5432/db"
    )
    assert normalize_database_url("sqlite:///./saathi.db") == "sqlite:///./saathi.db"


def test_production_secret_key_validation():
    insecure = Settings(ENVIRONMENT="production", SECRET_KEY="short")
    assert insecure.is_production() is True
    assert insecure.has_secure_secret_key() is False

    placeholder = Settings(ENVIRONMENT="production", SECRET_KEY="replace_with_a_secure_random_secret")
    assert placeholder.has_secure_secret_key() is False

    strong = Settings(ENVIRONMENT="production", SECRET_KEY="a" * 40)
    assert strong.has_secure_secret_key() is True


def test_voice_disabled_fallback(client, monkeypatch):
    headers = register_and_auth(client, "whisperoff@example.com")
    from backend.app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ENABLE_LOCAL_WHISPER", False)

    status_resp = client.get("/api/voice/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["enabled"] is False

    tr_resp = client.post(
        "/api/voice/transcribe",
        headers=headers,
        files={"file": ("clip.wav", b"RIFF0000", "audio/wav")},
    )
    assert tr_resp.status_code == 200
    assert tr_resp.json()["success"] is False
    assert "disabled" in tr_resp.json()["error"].lower()


def test_alembic_upgrade_removes_memory_and_creates_all_tables(tmp_path):
    db_path = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_path.as_posix()}"

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        env={"PATH": "", "SYSTEMROOT": r"C:\Windows", "DATABASE_URL": db_url},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    engine = create_engine(db_url)
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    profile_cols = {c["name"] for c in insp.get_columns("user_profiles")}
    engine.dispose()

    assert "user_memories" not in tables
    assert "memory_consent" not in profile_cols

    expected = {
        "users",
        "user_profiles",
        "reminders",
        "routine_tasks",
        "safety_checkins",
        "trusted_contacts",
        "household_tasks",
        "shopping_list_items",
        "social_reminders",
        "social_events",
        "event_reminders",
        "medications",
        "medication_reminders",
        "notification_preferences",
        "notifications",
        "chat_messages",
    }
    assert expected.issubset(tables)


def test_scheduler_reloads_pending_reminders_after_restart(test_db_session, monkeypatch):
    user = User(email="sched@example.com", full_name="Sched User", password_hash="hash")
    test_db_session.add(user)
    test_db_session.flush()

    rem = Reminder(
        user_id=user.id,
        title="Restart persistence reminder",
        category="general",
        remind_at=datetime.now(timezone.utc) + timedelta(hours=3),
        is_completed=False,
        notified=False,
    )
    test_db_session.add(rem)
    test_db_session.commit()

    scheduled_ids = []
    monkeypatch.setattr(scheduler_service, "SessionLocal", lambda: test_db_session)
    monkeypatch.setattr(test_db_session, "close", lambda: None)
    monkeypatch.setattr(
        scheduler_service,
        "schedule_reminder",
        lambda r: scheduled_ids.append(r.id) or f"reminder_{r.id}",
    )

    count = scheduler_service.sync_all_reminders_from_db()
    assert count == 1
    assert rem.id in scheduled_ids


def test_production_cors_origins_and_root_status(client):
    prod = Settings(
        ENVIRONMENT="production",
        FRONTEND_URL="https://saathi-frontend.vercel.app/",
        CORS_ORIGINS="https://saathi-frontend.vercel.app/, https://preview-saathi.vercel.app ",
    )
    origins = prod.cors_origins_list()
    assert origins == [
        "https://saathi-frontend.vercel.app",
        "https://preview-saathi.vercel.app",
    ]
    assert "http://localhost:5173" not in origins

    prod_default_local = Settings(ENVIRONMENT="production")
    assert prod_default_local.cors_origins_list() == []

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["health"] == "/api/health"


def test_secret_redaction_filter():
    import logging

    from backend.app.utils.logging_config import SecretRedactingFilter

    flt = SecretRedactingFilter()
    rec = logging.LogRecord(
        name="saathi.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Connected to postgresql+psycopg://saathi_user:supersecretpass@db.example.com:5432/saathi_ai with Bearer eyJhbGciOi.test",
        args=(),
        exc_info=None,
    )
    assert flt.filter(rec) is True
    assert "supersecretpass" not in rec.msg
    assert "eyJhbGciOi" not in rec.msg
    assert "[REDACTED]" in rec.msg
