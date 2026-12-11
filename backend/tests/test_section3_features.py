"""End-to-end coverage for Section 3 everyday assistance and family trust features."""

from backend.tests.conftest import register_and_auth


def test_family_invite_permissions_summary_and_task_assignment(client):
    owner_headers = register_and_auth(client, "section3-owner@example.com", name="Owner User")
    caregiver_headers = register_and_auth(client, "section3-caregiver@example.com", name="Caregiver User")

    invited = client.post(
        "/api/family/invites",
        headers=owner_headers,
        json={
            "name": "Caregiver User",
            "email": "section3-caregiver@example.com",
            "relationship_label": "Daughter",
            "role": "coordinate",
            "data_scopes": ["tasks", "summaries", "checkins"],
            "escalation_order": 1,
            "availability_preferences": "Weekdays 9-18",
        },
    )
    assert invited.status_code == 201
    invite_code = invited.json()["invite_code"]

    accepted = client.post(
        "/api/family/invites/accept",
        headers=caregiver_headers,
        json={"invite_code": invite_code},
    )
    assert accepted.status_code == 200
    member_id = accepted.json()["id"]

    task = client.post(
        "/api/tasks",
        headers=owner_headers,
        json={
            "title": "Cardiology visit",
            "task_type": "appointment",
            "due_at": "2026-12-20T10:30:00Z",
            "location_name": "City Hospital",
            "location_address": "Main Road",
            "checklist": {
                "documents": ["ID card", "Reports"],
                "transport": "cab",
                "contact_details": "Reception +91-1000",
                "clinician_questions": ["Is follow-up needed?"],
            },
            "requires_approval": True,
            "assigned_member_id": member_id,
            "follow_up_date": "2027-01-10",
            "follow_up_notes": "Repeat blood test",
            "create_follow_up_reminder": True,
        },
    )
    assert task.status_code == 201
    task_data = task.json()
    task_id = task_data["id"]
    assert task_data["status"] == "awaiting_approval"
    assert task_data["assigned_status"] == "offered"
    assert task_data["checklist"]["documents"] == ["ID card", "Reports"]

    owner_me = client.get("/api/auth/me", headers=owner_headers).json()
    owner_id = owner_me["id"]

    caregiver_view = client.get(
        "/api/tasks",
        headers=caregiver_headers,
        params={"owner_user_id": owner_id},
    )
    assert caregiver_view.status_code == 200

    caregiver_accept = client.post(
        f"/api/tasks/{task_id}/respond",
        headers=caregiver_headers,
        params={"owner_user_id": owner_id},
        json={"decision": "accept"},
    )
    assert caregiver_accept.status_code == 200
    assert caregiver_accept.json()["assigned_status"] == "accepted"

    cancelled = client.patch(
        f"/api/tasks/{task_id}/status",
        headers=owner_headers,
        json={"status": "cancelled", "reason": "Appointment postponed"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Summary sharing is off by default (consent-first): caregiver sees nothing until the older adult opts in.
    blocked_summary = client.get(
        "/api/family/summary",
        headers=caregiver_headers,
        params={"owner_user_id": owner_id, "period": "weekly"},
    )
    assert blocked_summary.status_code == 200
    assert blocked_summary.json()["sharing_enabled"] is False

    opt_in = client.put("/api/auth/profile", headers=owner_headers, json={"share_daily_summary": True})
    assert opt_in.status_code == 200, opt_in.text

    summary = client.get(
        "/api/family/summary",
        headers=caregiver_headers,
        params={"owner_user_id": owner_id, "period": "weekly"},
    )
    assert summary.status_code == 200
    assert summary.json()["sharing_enabled"] is True

    audit = client.get("/api/audit-logs", headers=owner_headers)
    assert audit.status_code == 200
    actions = {entry["action"] for entry in audit.json()}
    assert {"invited", "accepted", "requested", "cancelled"}.issubset(actions)


def test_family_permission_revocation_stops_caregiver_access(client):
    owner_headers = register_and_auth(client, "scope-owner@example.com", name="Scope Owner")
    caregiver_headers = register_and_auth(client, "scope-caregiver@example.com", name="Scope Caregiver")

    invited = client.post(
        "/api/family/invites",
        headers=owner_headers,
        json={
            "name": "Scope Caregiver",
            "email": "scope-caregiver@example.com",
            "role": "view",
            "data_scopes": ["tasks"],
        },
    )
    assert invited.status_code == 201
    member_id = invited.json()["id"]

    accepted = client.post(
        "/api/family/invites/accept",
        headers=caregiver_headers,
        json={"invite_code": invited.json()["invite_code"]},
    )
    assert accepted.status_code == 200

    owner_id = client.get("/api/auth/me", headers=owner_headers).json()["id"]
    permission_id = accepted.json()["active_permissions"][0]["id"]

    revoked = client.post(f"/api/family/permissions/{permission_id}/revoke", headers=owner_headers)
    assert revoked.status_code == 200

    denied = client.get("/api/tasks", headers=caregiver_headers, params={"owner_user_id": owner_id})
    assert denied.status_code == 403

    all_revoked = client.post(f"/api/family/members/{member_id}/revoke", headers=owner_headers)
    assert all_revoked.status_code == 200


def test_transport_service_catalog_and_checklist_update(client):
    headers = register_and_auth(client, "services-owner@example.com", name="Service Owner")

    services = client.get("/api/assistance/services", headers=headers, params={"service_type": "cab"})
    assert services.status_code == 200
    assert len(services.json()) >= 1
    service = services.json()[0]
    assert service["estimated_cost"]
    assert service["cancellation_policy"]

    created = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "title": "Hospital transport",
            "task_type": "appointment",
            "location_name": "Eye Clinic",
            "checklist": {
                "documents": ["Aadhaar", "Insurance card"],
                "transport": "clinic shuttle",
                "clinician_questions": ["Which test should I expect?"],
            },
            "transport_provider": service["provider_name"],
            "estimated_cost": service["estimated_cost"],
            "cancellation_policy": service["cancellation_policy"],
            "requires_approval": True,
        },
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    approved = client.post(
        f"/api/tasks/{task_id}/approve",
        headers=headers,
        json={"decision": "approve"},
    )
    assert approved.status_code == 200
    assert approved.json()["approval_state"] == "approved"

    checklist_update = client.put(
        f"/api/tasks/{task_id}",
        headers=headers,
        json={
            "checklist": {
                "documents": ["Aadhaar", "Insurance card"],
                "transport": "clinic shuttle",
                "clinician_questions": ["Which test should I expect?"],
                "checked_items": ["Aadhaar"],
            }
        },
    )
    assert checklist_update.status_code == 200
    assert checklist_update.json()["checklist"]["checked_items"] == ["Aadhaar"]
