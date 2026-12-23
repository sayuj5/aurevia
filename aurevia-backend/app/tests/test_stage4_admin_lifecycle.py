from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.models.audit import AuditLog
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


def _provision_and_activate_staff(
    client: TestClient,
    admin_token: str,
    name: str,
    email: str,
    role: str,
    new_password: str = "NewStrongPass123!",
) -> tuple[str, str]:
    create_resp = client.post(
        "/admin/staff",
        json={"display_name": name, "email": email, "role": role},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    temp_pw = data["temporary_password"]
    staff_id = data["user"]["id"]

    # First login indicates must_change_password=True
    first_login = client.post("/auth/login", json={"email": email, "password": temp_pw})
    assert first_login.status_code == 200
    assert first_login.json()["must_change_password"] is True
    temp_token = first_login.json()["access_token"]

    # Normal APIs are blocked until password is changed
    blocked = client.get("/cases", headers={"Authorization": f"Bearer {temp_token}"})
    assert blocked.status_code == 403

    # Change password
    ch_resp = client.post(
        "/auth/change-password",
        json={"current_password": temp_pw, "new_password": new_password},
        headers={"Authorization": f"Bearer {temp_token}"},
    )
    assert ch_resp.status_code == 200
    assert ch_resp.json()["must_change_password"] is False

    # Re-login with new password
    ok_login = client.post("/auth/login", json={"email": email, "password": new_password})
    assert ok_login.status_code == 200
    assert ok_login.json()["must_change_password"] is False
    return staff_id, ok_login.json()["access_token"]


def test_admin_staff_provisioning_and_rbac(client: TestClient):
    _, pat_token = _create_user(client, "pat_s4@example.com", "citizen")
    admin_id, admin_token = _create_user(client, "admin_s4@example.com", "admin")

    # Provision counselor, doctor, police
    c_id, c_token = _provision_and_activate_staff(
        client, admin_token, "Counselor One", "c_s4@example.com", "counselor"
    )
    d_id, _ = _provision_and_activate_staff(
        client, admin_token, "Doctor One", "d_s4@example.com", "doctor"
    )
    p_id, _ = _provision_and_activate_staff(
        client, admin_token, "Police One", "p_s4@example.com", "police"
    )

    # Staff directory omits hashed_password and temporary_password
    dir_resp = client.get("/admin/staff", headers={"Authorization": f"Bearer {admin_token}"})
    assert dir_resp.status_code == 200
    assert dir_resp.json()["total"] == 3
    assert "hashed_password" not in dir_resp.text
    assert "temporary_password" not in dir_resp.text

    # Non-admin staff & citizen cannot access admin endpoints
    for tok in (pat_token, c_token):
        assert client.get("/admin/overview", headers={"Authorization": f"Bearer {tok}"}).status_code == 403
        assert client.get("/admin/staff", headers={"Authorization": f"Bearer {tok}"}).status_code == 403
        assert client.get("/admin/audit-logs", headers={"Authorization": f"Bearer {tok}"}).status_code == 403
        assert (
            client.post(
                "/admin/staff",
                json={"display_name": "X", "email": "x@example.com", "role": "counselor"},
                headers={"Authorization": f"Bearer {tok}"},
            ).status_code
            == 403
        )

    # Duplicate email & invalid role rejected
    assert (
        client.post(
            "/admin/staff",
            json={"display_name": "Dup", "email": "C_S4@example.com", "role": "counselor"},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/admin/staff",
            json={"display_name": "BadRole", "email": "bad@example.com", "role": "admin"},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 422
    )

    # Admin cannot deactivate self or demote last active admin
    assert (
        client.patch(
            f"/admin/staff/{admin_id}/status",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/users/{admin_id}/role",
            json={"role": "counselor"},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )

    # Verify all 3 IDs exist
    assert c_id and d_id and p_id


def test_deactivation_revokes_jwt_blocks_assignment_and_reactivates(client: TestClient):
    _, pat_token = _create_user(client, "pat_deact@example.com", "citizen")
    _, admin_token = _create_user(client, "admin_deact@example.com", "admin")
    c_id, c_token = _provision_and_activate_staff(
        client, admin_token, "Deact Staff", "c_deact@example.com", "counselor", "PassDeact123!"
    )

    case_resp = client.post(
        "/assessment",
        json={"responses": ["Feeling stressed."], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {pat_token}"},
    )
    case_id = case_resp.json()["id"]

    # Assign while active
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": c_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Deactivate staff
    deact = client.patch(
        f"/admin/staff/{c_id}/status",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Existing JWT immediately rejected, login rejected
    assert client.get("/cases", headers={"Authorization": f"Bearer {c_token}"}).status_code == 401
    assert (
        client.post(
            "/auth/login",
            json={"email": "c_deact@example.com", "password": "PassDeact123!"},
        ).status_code
        == 401
    )

    # Admin sees assigned_to_active=False on existing case and overview count
    admin_cases = client.get("/cases", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert admin_cases[0]["assigned_to_active"] is False
    overview = client.get("/admin/overview", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert overview["inactive_staff"] == 1
    assert overview["cases_assigned_to_inactive_staff"] == 1

    # Unassign and verify inactive staff cannot receive new assignment
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": ""},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": c_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )

    # Reactivate -> login works again
    react = client.patch(
        f"/admin/staff/{c_id}/status",
        json={"is_active": True},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert react.status_code == 200
    assert (
        client.post(
            "/auth/login",
            json={"email": "c_deact@example.com", "password": "PassDeact123!"},
        ).status_code
        == 200
    )


def test_audit_logs_privacy_filtering_and_overview_counts(client: TestClient):
    _, pat_token = _create_user(client, "pat_audit@example.com", "citizen")
    _, admin_token = _create_user(client, "admin_audit@example.com", "admin")

    # Empty overview check (only 2 users, 0 cases)
    ov0 = client.get("/admin/overview", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert ov0["total_users"] == 2
    assert ov0["total_cases"] == 0

    c_id, c_token = _provision_and_activate_staff(
        client, admin_token, "Audit Counselor", "c_audit@example.com", "counselor"
    )

    # Submit crisis case -> creates new alert
    case = client.post(
        "/assessment",
        json={
            "responses": ["I cannot go on anymore.", "I want to end my life."],
            "incident_note": "Urgent",
            "language": "en",
        },
        headers={"Authorization": f"Bearer {pat_token}"},
    ).json()
    case_id = case["id"]

    # Assign case, acknowledge alert, create followup, create clinical note
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": c_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    alerts = client.get("/alerts", headers={"Authorization": f"Bearer {c_token}"}).json()["items"]
    assert len(alerts) == 1
    assert (
        client.patch(
            f"/alerts/{alerts[0]['id']}",
            json={"status": "acknowledged"},
            headers={"Authorization": f"Bearer {c_token}"},
        ).status_code
        == 200
    )

    future_iso = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert (
        client.post(
            "/followups",
            json={"case_id": case_id, "scheduled_for": future_iso, "notes": "Check-in"},
            headers={"Authorization": f"Bearer {c_token}"},
        ).status_code
        == 201
    )

    secret_note = "SUPER_SECRET_CLINICAL_NOTE_TEXT_999"
    assert (
        client.post(
            f"/cases/{case_id}/notes",
            json={"content": secret_note},
            headers={"Authorization": f"Bearer {c_token}"},
        ).status_code
        == 201
    )

    # Failed operation (invalid alert transition) must not create audit event
    db = TestingSessionLocal()
    try:
        before_count = db.query(AuditLog).count()
    finally:
        db.close()

    assert (
        client.patch(
            f"/alerts/{alerts[0]['id']}",
            json={"status": "acknowledged"},
            headers={"Authorization": f"Bearer {c_token}"},
        ).status_code
        == 400
    )

    db = TestingSessionLocal()
    try:
        after_count = db.query(AuditLog).count()
        assert after_count == before_count
    finally:
        db.close()

    # Audit log API returns events, never contains clinical note content or passwords
    logs_resp = client.get("/admin/audit-logs?limit=50", headers={"Authorization": f"Bearer {admin_token}"})
    assert logs_resp.status_code == 200
    assert secret_note not in logs_resp.text
    assert "StrongPass123!" not in logs_resp.text
    actions = {item["action"] for item in logs_resp.json()["items"]}
    assert {
        "staff.created",
        "staff.password_changed",
        "case.assigned",
        "alert.acknowledged",
        "followup.created",
        "clinical_note.created",
    }.issubset(actions)

    # Filtering works
    filtered = client.get(
        "/admin/audit-logs?action=case.assigned&target_type=case",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Overview counts match
    ov1 = client.get("/admin/overview", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert ov1["active_staff"] == 1
    assert ov1["total_cases"] == 1
    assert ov1["unassigned_cases"] == 0
    assert ov1["acknowledged_alerts"] == 1
