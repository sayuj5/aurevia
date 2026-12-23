from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.models.case import Alert
from app.models.user import User
from app.tests.conftest import TestingSessionLocal


def _create_user(
    client: TestClient,
    email: str,
    role: str = "citizen",
    password: str = "StrongPass123!",
) -> tuple[str, str]:
    reg = client.post(
        "/auth/register",
        json={"email": email, "password": password, "display_name": email.split("@")[0]},
    )
    assert reg.status_code == 201

    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        if role != "citizen":
            user.role = role
            db.commit()
        uid = user.id
    finally:
        db.close()

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return uid, login.json()["access_token"]


def _submit_crisis_assessment(client: TestClient, token: str) -> dict:
    resp = client.post(
        "/assessment",
        json={
            "responses": ["I cannot go on anymore.", "I want to end my life."],
            "incident_note": "Immediate danger.",
            "language": "en",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    return resp.json()


def test_alerts_lifecycle_rbac_and_duplicate_prevention(client: TestClient):
    _, pat_token = _create_user(client, "pat_alert@example.com", "citizen")
    counselor_id, counselor_token = _create_user(client, "c_alert@example.com", "counselor")
    _, other_counselor_token = _create_user(client, "c2_alert@example.com", "counselor")
    _, admin_token = _create_user(client, "a_alert@example.com", "admin")

    created = _submit_crisis_assessment(client, pat_token)
    assert created["tier"] in ("high", "critical")

    # Duplicate prevention check at DB level
    db = TestingSessionLocal()
    try:
        alerts = db.query(Alert).filter(Alert.assessment_id == created["assessment_id"]).all()
        assert len(alerts) == 1
        assert alerts[0].status == "new"
        assert alerts[0].tier == created["tier"]
        alert_id = alerts[0].id
    finally:
        db.close()

    # Citizen cannot access internal alerts
    assert client.get("/alerts", headers={"Authorization": f"Bearer {pat_token}"}).status_code == 403
    assert client.get(f"/alerts/{alert_id}", headers={"Authorization": f"Bearer {pat_token}"}).status_code == 403
    assert (
        client.patch(
            f"/alerts/{alert_id}",
            json={"status": "acknowledged"},
            headers={"Authorization": f"Bearer {pat_token}"},
        ).status_code
        == 403
    )

    # Unassigned counselor cannot view or modify
    assert client.get("/alerts", headers={"Authorization": f"Bearer {counselor_token}"}).json()["total"] == 0
    assert client.get(f"/alerts/{alert_id}", headers={"Authorization": f"Bearer {counselor_token}"}).status_code == 403
    assert (
        client.patch(
            f"/alerts/{alert_id}",
            json={"status": "acknowledged"},
            headers={"Authorization": f"Bearer {counselor_token}"},
        ).status_code
        == 403
    )

    # Admin can list all alerts and assign case to counselor
    admin_alerts = client.get("/alerts", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_alerts.status_code == 200
    assert admin_alerts.json()["total"] == 1

    assert (
        client.patch(
            f"/cases/{created['id']}",
            json={"assigned_to": counselor_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Assigned counselor can list, acknowledge, and resolve; other counselor cannot
    assert client.get("/alerts", headers={"Authorization": f"Bearer {counselor_token}"}).json()["total"] == 1
    assert client.get(f"/alerts/{alert_id}", headers={"Authorization": f"Bearer {other_counselor_token}"}).status_code == 403

    ack = client.patch(
        f"/alerts/{alert_id}",
        json={"status": "acknowledged"},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["is_read"] is True

    res = client.patch(
        f"/alerts/{alert_id}",
        json={"status": "resolved"},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"

    # Invalid transition from resolved -> acknowledged is rejected
    bad_transition = client.patch(
        f"/alerts/{alert_id}",
        json={"status": "acknowledged"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bad_transition.status_code == 400


def test_followups_lifecycle_and_rbac(client: TestClient):
    _, pat_token = _create_user(client, "pat_fu@example.com", "citizen")
    counselor_id, counselor_token = _create_user(client, "c_fu@example.com", "counselor")
    _, other_doctor_token = _create_user(client, "d_fu@example.com", "doctor")
    _, admin_token = _create_user(client, "a_fu@example.com", "admin")

    created = _submit_crisis_assessment(client, pat_token)
    case_id = created["id"]
    future_iso = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    past_iso = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()

    # Citizen cannot create or list internal follow-ups
    assert (
        client.post(
            "/followups",
            json={"case_id": case_id, "scheduled_for": future_iso},
            headers={"Authorization": f"Bearer {pat_token}"},
        ).status_code
        == 403
    )
    assert client.get("/followups", headers={"Authorization": f"Bearer {pat_token}"}).status_code == 403

    # Unassigned counselor cannot create follow-up
    assert (
        client.post(
            "/followups",
            json={"case_id": case_id, "scheduled_for": future_iso},
            headers={"Authorization": f"Bearer {counselor_token}"},
        ).status_code
        == 403
    )

    # Admin assigns case to counselor
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": counselor_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Past scheduled_for is rejected
    assert (
        client.post(
            "/followups",
            json={"case_id": case_id, "scheduled_for": past_iso},
            headers={"Authorization": f"Bearer {counselor_token}"},
        ).status_code
        == 400
    )

    # Assigned counselor creates follow-up
    fu_resp = client.post(
        "/followups",
        json={"case_id": case_id, "scheduled_for": future_iso, "notes": "Check safety plan"},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert fu_resp.status_code == 201
    fu_data = fu_resp.json()
    assert fu_data["created_by"] == counselor_id
    assert fu_data["status"] == "scheduled"
    fu_id = fu_data["id"]

    # Unassigned doctor cannot view or modify
    assert client.get(f"/followups/{fu_id}", headers={"Authorization": f"Bearer {other_doctor_token}"}).status_code == 403
    assert (
        client.patch(
            f"/followups/{fu_id}",
            json={"status": "completed"},
            headers={"Authorization": f"Bearer {other_doctor_token}"},
        ).status_code
        == 403
    )

    # Complete follow-up, then verify invalid transition from completed -> scheduled is rejected
    done_resp = client.patch(
        f"/followups/{fu_id}",
        json={"status": "completed"},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert done_resp.status_code == 200
    assert done_resp.json()["status"] == "completed"

    bad_fu = client.patch(
        f"/followups/{fu_id}",
        json={"status": "scheduled"},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert bad_fu.status_code == 400


def test_clinical_notes_rbac_and_patient_isolation(client: TestClient):
    _, pat_token = _create_user(client, "pat_notes@example.com", "citizen")
    counselor_id, counselor_token = _create_user(client, "c_notes@example.com", "counselor")
    doctor_id, doctor_token = _create_user(client, "d_notes@example.com", "doctor")
    police_id, police_token = _create_user(client, "p_notes@example.com", "police")
    _, admin_token = _create_user(client, "a_notes@example.com", "admin")

    created = _submit_crisis_assessment(client, pat_token)
    case_id = created["id"]

    # Unassigned counselor cannot read or create notes
    assert client.get(f"/cases/{case_id}/notes", headers={"Authorization": f"Bearer {counselor_token}"}).status_code == 403
    assert (
        client.post(
            f"/cases/{case_id}/notes",
            json={"content": "Unassigned note"},
            headers={"Authorization": f"Bearer {counselor_token}"},
        ).status_code
        == 403
    )

    # Assign case to counselor
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": counselor_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Counselor creates note (forged author_id ignored by schema, server sets counselor_id)
    note_resp = client.post(
        f"/cases/{case_id}/notes",
        json={"content": "Confidential counselor observation", "author_id": "forged-id"},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert note_resp.status_code == 201
    note = note_resp.json()
    assert note["author_id"] == counselor_id
    assert note["content"] == "Confidential counselor observation"

    # Reassign to doctor -> doctor can read & create notes
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": doctor_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    doc_notes = client.get(f"/cases/{case_id}/notes", headers={"Authorization": f"Bearer {doctor_token}"})
    assert doc_notes.status_code == 200
    assert doc_notes.json()["total"] == 1
    doc_create = client.post(
        f"/cases/{case_id}/notes",
        json={"content": "Doctor follow-up observation"},
        headers={"Authorization": f"Bearer {doctor_token}"},
    )
    assert doc_create.status_code == 201

    # Reassign to police -> police STILL cannot access clinical notes!
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": police_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    assert client.get(f"/cases/{case_id}/notes", headers={"Authorization": f"Bearer {police_token}"}).status_code == 403
    assert (
        client.post(
            f"/cases/{case_id}/notes",
            json={"content": "Police attempt"},
            headers={"Authorization": f"Bearer {police_token}"},
        ).status_code
        == 403
    )

    # Citizen cannot access clinical notes, and notes never appear in patient APIs
    assert client.get(f"/cases/{case_id}/notes", headers={"Authorization": f"Bearer {pat_token}"}).status_code == 403
    pat_hist = client.get("/patient/assessments", headers={"Authorization": f"Bearer {pat_token}"})
    assert pat_hist.status_code == 200
    assert "Confidential counselor observation" not in pat_hist.text
    assert "Doctor follow-up observation" not in pat_hist.text
