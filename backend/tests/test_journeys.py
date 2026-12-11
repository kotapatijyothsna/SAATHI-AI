"""Care Journey Orchestrator: blueprint Section 4 differentiators and Section 8 demo scenario."""

from datetime import datetime, timedelta, timezone

from backend.app.models.journey import JourneyStep
from backend.tests.conftest import register_and_auth


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _invite(client, owner_headers, caregiver_headers, email, name, prefs="", order=1, scopes=("tasks",)):
    invited = client.post(
        "/api/family/invites",
        headers=owner_headers,
        json={
            "name": name,
            "email": email,
            "relationship_label": "Family",
            "role": "coordinate",
            "data_scopes": list(scopes),
            "escalation_order": order,
            "availability_preferences": prefs,
        },
    )
    assert invited.status_code == 201, invited.text
    accepted = client.post(
        "/api/family/invites/accept", headers=caregiver_headers, json={"invite_code": invited.json()["invite_code"]}
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()["id"]


def _step(journey: dict, key: str) -> dict:
    return next(s for s in journey["steps"] if s["step_key"] == key)


def _act(client, headers, journey_id, step_id, action, owner_user_id=None, **extra):
    params = {"owner_user_id": owner_user_id} if owner_user_id else None
    return client.post(
        f"/api/journeys/{journey_id}/steps/{step_id}/actions",
        headers=headers,
        params=params,
        json={"action": action, **extra},
    )


def test_understand_asks_for_missing_details_and_saves_nothing(client):
    headers = register_and_auth(client, "journey-understand@example.com")
    resp = client.post(
        "/api/journeys/understand",
        headers=headers,
        json={"request_text": "I have a hospital appointment tomorrow at 10. I need a ride and someone to come with me."},
    )
    assert resp.status_code == 200, resp.text
    intent = resp.json()
    assert intent["journey_type"] == "appointment"
    assert intent["appointment_time"] == "10:00"
    assert intent["needs_transport"] is True
    assert intent["needs_companion"] is True
    assert intent["missing_fields"] == ["location_name"]
    assert intent["questions"] == ["Which hospital or clinic is it at?"]
    assert intent["extraction_source"] == "rules"
    assert client.get("/api/journeys", headers=headers).json() == []

    telugu = client.post(
        "/api/journeys/understand",
        headers=headers,
        json={"request_text": "రేపు 10 గంటలకు ఆసుపత్రి అపాయింట్‌మెంట్ ఉంది, ఆటో కావాలి"},
    ).json()
    assert telugu["needs_transport"] is True
    assert telugu["questions"] == ["ఏ ఆసుపత్రి లేదా క్లినిక్?"]


def test_create_validates_deterministically(client):
    headers = register_and_auth(client, "journey-validate@example.com")
    past = client.post(
        "/api/journeys",
        headers=headers,
        json={
            "request_text": "appointment",
            "journey_type": "appointment",
            "appointment_at": _iso(datetime.now(timezone.utc) - timedelta(hours=1)),
            "location_name": "City Hospital",
        },
    )
    assert past.status_code == 422
    no_place = client.post(
        "/api/journeys",
        headers=headers,
        json={
            "request_text": "appointment",
            "journey_type": "appointment",
            "appointment_at": _iso(datetime.now(timezone.utc) + timedelta(days=1)),
        },
    )
    assert no_place.status_code == 422


def test_full_demo_journey(client, test_db_session):
    owner_headers = register_and_auth(client, "journey-owner@example.com", name="Lakshmi Devi")
    priya_headers = register_and_auth(client, "journey-priya@example.com", name="Priya")
    ravi_headers = register_and_auth(client, "journey-ravi@example.com", name="Ravi")
    owner_id = client.get("/api/auth/me", headers=owner_headers).json()["id"]

    ravi_id = _invite(client, owner_headers, ravi_headers, "journey-ravi@example.com", "Ravi", "Evenings only", order=1)
    priya_id = _invite(
        client, owner_headers, priya_headers, "journey-priya@example.com", "Priya", "Happy to do hospital appointments", order=2
    )

    appt = (datetime.now(timezone.utc) + timedelta(days=1)).replace(microsecond=0)
    created = client.post(
        "/api/journeys",
        headers=owner_headers,
        json={
            "request_text": "I have a hospital appointment tomorrow at 10. I need a ride and someone to come with me.",
            "journey_type": "appointment",
            "appointment_at": _iso(appt),
            "location_name": "Apollo Hospital",
            "purpose": "Cardiology check-up",
            "needs_transport": True,
            "needs_companion": True,
            "idempotency_key": "demo-1",
        },
    )
    assert created.status_code == 201, created.text
    j = created.json()
    jid = j["id"]
    keys = [s["step_key"] for s in j["steps"]]
    assert keys == ["confirm_appointment", "prepare_documents", "arrange_transport", "companion", "attend", "follow_up"]
    assert _step(j, "attend")["depends_on"] == ["confirm_appointment", "prepare_documents", "arrange_transport", "companion"]
    assert j["reminder_id"] is not None

    # Idempotent create: same key returns the same journey, no duplicate.
    again = client.post(
        "/api/journeys",
        headers=owner_headers,
        json={"request_text": "dup", "journey_type": "appointment", "appointment_at": _iso(appt),
              "location_name": "Apollo Hospital", "idempotency_key": "demo-1"},
    )
    assert again.json()["id"] == jid
    assert len(client.get("/api/journeys", headers=owner_headers).json()) == 1

    # Allocator picked Priya (declared preference) over Ravi (higher escalation order) and offered — not assigned.
    companion = _step(j, "companion")
    assert companion["owner_member_id"] == priya_id
    assert companion["owner_status"] == "offered"
    assert "complete" not in companion["allowed_actions"]

    # Transport is held for approval and cannot be completed early.
    transport = _step(j, "arrange_transport")
    assert transport["status"] == "awaiting_approval"
    assert transport["is_simulated"] is True
    early = _act(client, owner_headers, jid, transport["id"], "complete")
    assert early.status_code == 409

    # Ravi cannot accept an offer made to Priya.
    wrong = _act(client, ravi_headers, jid, companion["id"], "accept", owner_user_id=owner_id)
    assert wrong.status_code == 403

    # Priya accepts from her own account.
    acc = _act(client, priya_headers, jid, companion["id"], "accept", owner_user_id=owner_id)
    assert acc.status_code == 200, acc.text
    assert _step(acc.json(), "companion")["owner_status"] == "accepted"

    # Older adult confirms the appointment with the clinic, then approves the ride.
    j = _act(client, owner_headers, jid, _step(j, "confirm_appointment")["id"], "complete", note="Clinic confirmed").json()
    assert _step(j, "confirm_appointment")["verified_by"].startswith("Lakshmi Devi")
    j = _act(client, owner_headers, jid, transport["id"], "approve").json()
    assert _step(j, "arrange_transport")["status"] == "approved"
    j = _act(client, owner_headers, jid, transport["id"], "submit").json()
    ref = _step(j, "arrange_transport")["provider_reference"]
    assert _step(j, "arrange_transport")["status"] == "submitted"
    assert ref.startswith("SIM-")
    # Submitted is not done.
    assert _act(client, owner_headers, jid, transport["id"], "complete").status_code == 409
    j = _act(client, owner_headers, jid, transport["id"], "simulate_provider_confirm").json()
    assert _step(j, "arrange_transport")["status"] == "provider_confirmed"
    assert "SIMULATED" in _step(j, "arrange_transport")["verification_note"]

    # Attend cannot be marked before the appointment happens.
    assert _act(client, owner_headers, jid, _step(j, "attend")["id"], "complete").status_code == 409

    # Recovery engine: moving the appointment proposes dependent updates; nothing changes yet.
    new_appt = appt + timedelta(hours=3)
    proposed = client.post(
        f"/api/journeys/{jid}/reschedule", headers=owner_headers, json={"new_appointment_at": _iso(new_appt)}
    )
    assert proposed.status_code == 200, proposed.text
    pj = proposed.json()
    proposal = pj["proposals"][-1]
    assert proposal["status"] == "pending"
    impacted = {i["step_key"]: i["effect"] for i in proposal["impacts"]}
    assert "re-confirmed" in impacted["confirm_appointment"]
    assert "re-approve" in impacted["arrange_transport"]
    assert "Priya" in impacted["companion"]
    assert "reminder" in impacted
    assert _step(pj, "arrange_transport")["status"] == "provider_confirmed"  # unchanged until applied

    applied = client.post(
        f"/api/journeys/{jid}/proposals/{proposal['id']}/decision", headers=owner_headers, json={"decision": "apply"}
    )
    assert applied.status_code == 200, applied.text
    aj = applied.json()
    assert aj["appointment_at"].startswith(_iso(new_appt)[:16])
    assert _step(aj, "arrange_transport")["status"] == "awaiting_approval"
    assert _step(aj, "arrange_transport")["needs_reconfirmation"] is True
    assert _step(aj, "arrange_transport")["provider_reference"] is None
    assert _step(aj, "confirm_appointment")["status"] == "proposed"
    assert _step(aj, "companion")["owner_status"] == "offered"
    assert aj["status"] == "active"

    # Exception handling: provider failure surfaces next permitted options.
    t_id = transport["id"]
    _act(client, owner_headers, jid, t_id, "approve")
    _act(client, owner_headers, jid, t_id, "submit")
    failed = _act(client, owner_headers, jid, t_id, "simulate_provider_fail").json()
    fstep = _step(failed, "arrange_transport")
    assert fstep["status"] == "failed"
    assert fstep["exception_options"]
    assert set(fstep["allowed_actions"]) == {"retry", "skip"}

    # Audit trail covers request, offer, accept, approve, change proposal & application.
    audit = client.get("/api/audit-logs", headers=owner_headers).json()
    actions = {a["action"] for a in audit if a["object_type"] == "care_journey"}
    assert {"requested", "offered", "accept", "approve", "submit", "change_proposed", "change_applied"} <= actions

    # Workload board shows who carries what.
    board = {r["name"]: r for r in client.get("/api/journeys/workload", headers=owner_headers).json()}
    assert board["Priya"]["offered"] == 1

    # Journey completes only when every step is completed or skipped by a human.
    db_journey_steps = test_db_session.query(JourneyStep).filter(JourneyStep.journey_id == jid).all()
    assert all(s.status != "completed" or s.verified_by for s in db_journey_steps)


def test_decline_and_timeout_reallocate_then_escalate(client, test_db_session):
    owner_headers = register_and_auth(client, "alloc-owner@example.com", name="Owner")
    a_headers = register_and_auth(client, "alloc-a@example.com", name="Anil")
    b_headers = register_and_auth(client, "alloc-b@example.com", name="Bhavana")
    c_headers = register_and_auth(client, "alloc-c@example.com", name="NoConsent")
    owner_id = client.get("/api/auth/me", headers=owner_headers).json()["id"]
    a_id = _invite(client, owner_headers, a_headers, "alloc-a@example.com", "Anil", order=2)
    b_id = _invite(client, owner_headers, b_headers, "alloc-b@example.com", "Bhavana", order=3)
    # Opted-in but did NOT consent to task sharing -> never offered.
    _invite(client, owner_headers, c_headers, "alloc-c@example.com", "NoConsent", order=1, scopes=("checkins",))

    j = client.post(
        "/api/journeys",
        headers=owner_headers,
        json={
            "request_text": "Eye check-up, someone come with me",
            "journey_type": "appointment",
            "appointment_at": _iso(datetime.now(timezone.utc) + timedelta(days=2)),
            "location_name": "Eye Clinic",
            "needs_companion": True,
        },
    ).json()
    comp = _step(j, "companion")
    assert comp["owner_member_id"] == a_id

    declined = _act(client, a_headers, j["id"], comp["id"], "decline", owner_user_id=owner_id).json()
    assert _step(declined, "companion")["owner_member_id"] == b_id
    assert _step(declined, "companion")["owner_status"] == "offered"

    # Bhavana never answers: expire the offer -> nobody left -> escalate to older adult.
    row = test_db_session.query(JourneyStep).filter(JourneyStep.id == comp["id"]).first()
    row.offer_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    test_db_session.commit()
    after = client.get(f"/api/journeys/{j['id']}", headers=owner_headers).json()
    assert _step(after, "companion")["owner_status"] == "unassigned"
    audit_actions = [a["action"] for a in client.get("/api/audit-logs", headers=owner_headers).json()]
    assert "escalated" in audit_actions
    notes = client.get("/api/notifications", headers=owner_headers).json()
    assert any("Nobody has accepted" in n["title"] for n in notes)


def test_view_only_family_cannot_coordinate_or_approve(client):
    owner_headers = register_and_auth(client, "perm-owner@example.com", name="Owner")
    viewer_headers = register_and_auth(client, "perm-viewer@example.com", name="Viewer")
    owner_id = client.get("/api/auth/me", headers=owner_headers).json()["id"]
    invited = client.post(
        "/api/family/invites",
        headers=owner_headers,
        json={"name": "Viewer", "email": "perm-viewer@example.com", "role": "view", "data_scopes": ["tasks"]},
    ).json()
    client.post("/api/family/invites/accept", headers=viewer_headers, json={"invite_code": invited["invite_code"]})

    j = client.post(
        "/api/journeys",
        headers=owner_headers,
        json={
            "request_text": "ride to clinic",
            "journey_type": "appointment",
            "appointment_at": _iso(datetime.now(timezone.utc) + timedelta(days=1)),
            "location_name": "City Clinic",
            "needs_transport": True,
        },
    ).json()
    assert client.get(f"/api/journeys/{j['id']}", headers=viewer_headers, params={"owner_user_id": owner_id}).status_code == 200
    transport = _step(j, "arrange_transport")
    assert _act(client, viewer_headers, j["id"], transport["id"], "approve", owner_user_id=owner_id).status_code == 403
    assert _act(client, viewer_headers, j["id"], transport["id"], "skip", owner_user_id=owner_id).status_code == 403
    stranger = register_and_auth(client, "perm-stranger@example.com")
    assert client.get("/api/journeys", headers=stranger, params={"owner_user_id": owner_id}).status_code == 403


def test_refill_journey_and_cancel(client):
    headers = register_and_auth(client, "refill@example.com")
    intent = client.post(
        "/api/journeys/understand", headers=headers, json={"request_text": "My BP tablets are running out, need a refill of amlodipine"}
    ).json()
    assert intent["journey_type"] == "refill" and intent["missing_fields"] == []
    j = client.post(
        "/api/journeys",
        headers=headers,
        json={"request_text": "refill", "journey_type": "refill", "purpose": intent["purpose"]},
    ).json()
    assert [s["step_key"] for s in j["steps"]] == ["confirm_medicine", "request_refill", "receive_refill"]
    assert _step(j, "request_refill")["status"] == "awaiting_approval"
    cancelled = client.post(f"/api/journeys/{j['id']}/cancel", headers=headers).json()
    assert cancelled["status"] == "cancelled"
    assert all(s["status"] == "cancelled" for s in cancelled["steps"])
    assert all(s["allowed_actions"] == [] for s in cancelled["steps"])


def test_journey_completes_only_after_every_step_is_verified(client, test_db_session):
    from backend.app.models.journey import CareJourney

    headers = register_and_auth(client, "complete@example.com", name="Kamala")
    j = client.post(
        "/api/journeys",
        headers=headers,
        json={
            "request_text": "Diabetes check-up",
            "journey_type": "appointment",
            "appointment_at": _iso(datetime.now(timezone.utc) + timedelta(days=1)),
            "location_name": "City Hospital",
        },
    ).json()
    jid = j["id"]
    for key in ("confirm_appointment", "prepare_documents"):
        j = _act(client, headers, jid, _step(j, key)["id"], "complete").json()
    assert j["status"] == "active"
    assert _act(client, headers, jid, _step(j, "follow_up")["id"], "complete").status_code == 409  # depends on attend

    # Time passes: the appointment is now.
    row = test_db_session.query(CareJourney).filter(CareJourney.id == jid).first()
    row.appointment_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    test_db_session.commit()

    j = _act(client, headers, jid, _step(j, "attend")["id"], "complete", note="Visited doctor").json()
    j = _act(client, headers, jid, _step(j, "follow_up")["id"], "complete", note="Next visit in 3 months").json()
    assert j["status"] == "completed"
    assert j["progress"]["completed"] == j["progress"]["total"]
    assert all(s["verified_by"] for s in j["steps"])
