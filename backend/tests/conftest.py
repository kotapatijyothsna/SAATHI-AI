"""Pytest fixtures for isolated SQLite backend and agent testing."""

import os
import sys
from pathlib import Path

os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["JOURNEY_LLM_ENABLED"] = "false"
os.environ["SMTP_USER"] = ""  # never send real email from tests, even if backend/.env has SMTP set
os.environ["SMTP_PASSWORD"] = ""  # deterministic rule-based intent parsing in tests

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.middleware.rate_limit import limiter

limiter.enabled = False


@pytest.fixture()
def test_db_session(tmp_path):
    db_file = tmp_path / "test_saathi.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def client(test_db_session):
    def override_get_db():
        try:
            yield test_db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_auth(client: TestClient, email: str, password: str = "StrongPass123!", name: str = "Asha Rao") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": name, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
