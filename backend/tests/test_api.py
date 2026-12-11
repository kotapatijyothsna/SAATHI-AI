"""Backend API integration and security tests for Phase 1."""

from datetime import datetime, timedelta, timezone

from backend.tests.conftest import register_and_auth


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["app"] == "SAATHI AI"
    assert "ai_configured" in data


def test_register_login_profile_and_auth_guards(client):
    # Unauthenticated request must fail
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401

    headers = register_and_auth(client, "asha@example.com", "SecurePass123!", "Asha Rao")

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={"email": "asha@example.com", "full_name": "Asha", "password": "SecurePass123!"},
    )
    assert dup.status_code == 409

    # Wrong password fails login
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "asha@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Valid login returns token
    good_login = client.post(
        "/api/auth/login",
        json={"email": "asha@example.com", "password": "SecurePass123!"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["email"] == "asha@example.com"

    # Profile update persists
    upd = client.put(
        "/api/auth/profile",
        headers=headers,
        json={"preferred_language": "te", "living_situation": "Living independently"},
    )
    assert upd.status_code == 200
    assert upd.json()["profile"]["preferred_language"] == "te"


def test_reminders_crud_and_user_isolation(client):
    user1_headers = register_and_auth(client, "u1@example.com")
    user2_headers = register_and_auth(client, "u2@example.com")

    remind_time = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    create_resp = client.post(
        "/api/reminders",
        headers=user1_headers,
        json={
            "title": "Drink water",
            "description": "1 glass of water",
            "category": "water",
            "remind_at": remind_time,
            "is_recurring": True,
            "recurrence_pattern": "daily",
        },
    )
    assert create_resp.status_code == 201
    rem_id = create_resp.json()["id"]

    # User 2 cannot view, edit, complete, or delete User 1's reminder
    assert client.get("/api/reminders", headers=user2_headers).json() == []
    assert client.put(f"/api/reminders/{rem_id}", headers=user2_headers, json={"title": "Hacked"}).status_code == 404
    assert client.patch(f"/api/reminders/{rem_id}/complete", headers=user2_headers).status_code == 404
    assert client.delete(f"/api/reminders/{rem_id}", headers=user2_headers).status_code == 404

    # Update reminder
    upd_resp = client.put(
        f"/api/reminders/{rem_id}",
        headers=user1_headers,
        json={"title": "Drink warm water"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["title"] == "Drink warm water"

    # Complete reminder
    comp_resp = client.patch(f"/api/reminders/{rem_id}/complete", headers=user1_headers)
    assert comp_resp.status_code == 200
    assert comp_resp.json()["is_completed"] is True

    # Delete reminder
    del_resp = client.delete(f"/api/reminders/{rem_id}", headers=user1_headers)
    assert del_resp.status_code == 204
    assert client.get("/api/reminders", headers=user1_headers).json() == []


def test_routines_household_and_dashboard_summary(client):
    headers = register_and_auth(client, "planner@example.com", name="Kiran Kumar")

    # Routine tasks
    r1 = client.post(
        "/api/routines",
        headers=headers,
        json={"title": "Morning walk", "routine_type": "morning", "scheduled_time": "06:30"},
    )
    r2 = client.post(
        "/api/routines",
        headers=headers,
        json={"title": "Read 10 pages", "routine_type": "evening", "scheduled_time": "21:00"},
    )
    assert r1.status_code == 201 and r2.status_code == 201
    r1_id = r1.json()["id"]
    assert client.patch(f"/api/routines/{r1_id}/complete", headers=headers).json()["is_completed"] is True

    # Household task & shopping item
    ht = client.post(
        "/api/household/tasks",
        headers=headers,
        json={"title": "Pay electricity bill", "category": "bill"},
    )
    assert ht.status_code == 201

    si = client.post(
        "/api/household/shopping",
        headers=headers,
        json={"name": "Milk", "quantity": "2 liters", "category": "groceries"},
    )
    assert si.status_code == 201

    # Dashboard aggregates real DB counts
    dash = client.get("/api/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    summary = dash.json()
    assert summary["total_routine_tasks"] == 2
    assert summary["completed_routine_tasks"] == 1
    assert summary["routine_progress_percent"] == 50
    assert summary["pending_household_tasks"] == 1
    assert summary["shopping_items_remaining"] == 1


def test_validation_errors_and_notifications(client, test_db_session):
    headers = register_and_auth(client, "val@example.com")

    # Recurring reminder without recurrence_pattern fails with 422
    bad_rem = client.post(
        "/api/reminders",
        headers=headers,
        json={
            "title": "Bad recurring",
            "category": "general",
            "remind_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "is_recurring": True,
        },
    )
    assert bad_rem.status_code == 422

    # Invalid routine scheduled_time fails with 422
    bad_routine = client.post(
        "/api/routines",
        headers=headers,
        json={"title": "Bad time", "routine_type": "morning", "scheduled_time": "25:99"},
    )
    assert bad_routine.status_code == 422

    # Notifications creation & mark-read
    from backend.app.models.notification import Notification
    from backend.app.models.user import User

    user = test_db_session.query(User).filter(User.email == "val@example.com").first()
    notif = Notification(
        user_id=user.id,
        title="Reminder: Drink water",
        message="Scheduled water reminder is due now.",
        notification_type="reminder",
    )
    test_db_session.add(notif)
    test_db_session.commit()
    test_db_session.refresh(notif)

    list_resp = client.get("/api/notifications", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.json()[0]["is_read"] is False

    read_resp = client.patch(f"/api/notifications/{notif.id}/read", headers=headers)
    assert read_resp.status_code == 200
    assert read_resp.json()["is_read"] is True

