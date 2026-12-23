from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.models.user import User
from app.services.audit_service import _sanitize_details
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


def test_audit_sanitization_is_recursive():
    raw = {
        "case_id": "c-1",
        "password": "plain",
        "nested": {
            "token": "jwt-123",
            "safe_key": "ok",
            "items": [
                {"secret": "s1", "status": "open"},
                [{"api_key": "k1", "content": "secret note", "count": 2}],
            ],
        },
        "custom_obj": object(),
    }
    sanitized = _sanitize_details(raw)
    assert "password" not in sanitized
    assert "token" not in sanitized["nested"]
    assert sanitized["nested"]["safe_key"] == "ok"
    assert sanitized["nested"]["items"][0] == {"status": "open"}
    assert sanitized["nested"]["items"][1][0] == {"count": 2}
    assert isinstance(sanitized["custom_obj"], str)


def test_e2e_workflow_a_provisioning_and_password_rotation(client: TestClient):
    _, admin_token = _create_user(client, "admin_wfa@example.com", "admin")

    for role in ("counselor", "doctor", "police"):
        email = f"{role}_wfa@example.com"
        create_resp = client.post(
            "/admin/staff",
            json={"display_name": f"{role} WFA", "email": email, "role": role},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert create_resp.status_code == 201
        body = create_resp.json()
        assert body["user"]["is_active"] is True
        assert body["user"]["must_change_password"] is True
        temp_pw = body["temporary_password"]

        # Login with temporary password
        l1 = client.post("/auth/login", json={"email": email, "password": temp_pw})
        assert l1.status_code == 200
        assert l1.json()["must_change_password"] is True
        temp_tok = l1.json()["access_token"]

        # Normal APIs and WebSocket are blocked while must_change_password=True
        assert client.get("/cases", headers={"Authorization": f"Bearer {temp_tok}"}).status_code == 403
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/api/v1/ws?token={temp_tok}"):
                pass

        # Rotate password
        new_pw = "RotatedStrongPass123!"
        rot = client.post(
            "/auth/change-password",
            json={"current_password": temp_pw, "new_password": new_pw},
            headers={"Authorization": f"Bearer {temp_tok}"},
        )
        assert rot.status_code == 200
        assert rot.json()["must_change_password"] is False

        # Old temporary password no longer works
        assert client.post("/auth/login", json={"email": email, "password": temp_pw}).status_code == 401

        # New password works and normal APIs succeed
        l2 = client.post("/auth/login", json={"email": email, "password": new_pw})
        assert l2.status_code == 200
        assert client.get("/cases", headers={"Authorization": f"Bearer {l2.json()['access_token']}"}).status_code == 200


def test_e2e_workflow_b_c_d_assignment_deactivation_clinical_and_role_isolation(client: TestClient):
    _, admin_token = _create_user(client, "admin_e2e@example.com", "admin")
    _, cit_token = _create_user(client, "cit_e2e@example.com", "citizen")
    c_id, c_token = _create_user(client, "c_e2e@example.com", "counselor")
    d_id, d_token = _create_user(client, "d_e2e@example.com", "doctor")
    p_id, p_token = _create_user(client, "p_e2e@example.com", "police")

    # Citizen submits high/crisis assessment
    case = client.post(
        "/assessment",
        json={
            "responses": ["I cannot go on anymore.", "I want to end my life."],
            "incident_note": "Urgent",
            "language": "en",
        },
        headers={"Authorization": f"Bearer {cit_token}"},
    ).json()
    case_id = case["id"]

    # Assign to counselor
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": c_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Active counselor can connect WebSocket and access case
    with client.websocket_connect(f"/api/v1/ws?token={c_token}") as ws:
        ws.send_text("ping")
        assert ws.receive_json()["type"] == "ack"

    # Workflow C: alert ack, followup create + complete, clinical note create + update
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
    fu = client.post(
        "/followups",
        json={
            "case_id": case_id,
            "scheduled_for": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "notes": "Follow-up call",
        },
        headers={"Authorization": f"Bearer {c_token}"},
    ).json()
    assert (
        client.patch(
            f"/followups/{fu['id']}",
            json={"status": "completed"},
            headers={"Authorization": f"Bearer {c_token}"},
        ).status_code
        == 200
    )
    secret_note_text = "CLINICAL_NOTE_PRIVATE_CONTENT_XYZ"
    note = client.post(
        f"/cases/{case_id}/notes",
        json={"content": secret_note_text},
        headers={"Authorization": f"Bearer {c_token}"},
    ).json()
    assert (
        client.patch(
            f"/notes/{note['id']}",
            json={"content": f"{secret_note_text}_EDITED"},
            headers={"Authorization": f"Bearer {c_token}"},
        ).status_code
        == 200
    )

    # Deactivate counselor -> JWT and WebSocket rejected, inactive assignee visible to admin
    assert (
        client.patch(
            f"/admin/staff/{c_id}/status",
            json={"is_active": False},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    assert client.get("/cases", headers={"Authorization": f"Bearer {c_token}"}).status_code == 401
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/ws?token={c_token}"):
            pass

    admin_case = client.get(f"/cases/{case_id}", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert admin_case["assigned_to"] == c_id
    assert admin_case["assigned_to_active"] is False

    # Inactive counselor cannot receive new assignment; reassign to doctor works
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": c_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": d_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    # Reactivate counselor -> can login again, historical case remains assigned to doctor
    assert (
        client.patch(
            f"/admin/staff/{c_id}/status",
            json={"is_active": True},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    assert client.post("/auth/login", json={"email": "c_e2e@example.com", "password": "StrongPass123!"}).status_code == 200
    assert client.get(f"/cases/{case_id}", headers={"Authorization": f"Bearer {d_token}"}).status_code == 200

    # Reassign to police -> police sees alerts/followups, blocked from clinical notes
    assert (
        client.patch(
            f"/cases/{case_id}",
            json={"assigned_to": p_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    assert client.get("/alerts", headers={"Authorization": f"Bearer {p_token}"}).json()["total"] == 1
    assert client.get("/followups", headers={"Authorization": f"Bearer {p_token}"}).json()["total"] == 1
    assert client.get(f"/cases/{case_id}/notes", headers={"Authorization": f"Bearer {p_token}"}).status_code == 403

    # Audit logs: admin sees all events, clinical note text never present, non-admins denied
    assert client.get("/admin/audit-logs", headers={"Authorization": f"Bearer {p_token}"}).status_code == 403
    assert client.get("/admin/audit-logs", headers={"Authorization": f"Bearer {cit_token}"}).status_code == 403
    logs = client.get("/admin/audit-logs?limit=50", headers={"Authorization": f"Bearer {admin_token}"})
    assert logs.status_code == 200
    assert secret_note_text not in logs.text


def test_last_admin_cannot_be_demoted_with_two_admins_reduced_to_one(client: TestClient):
    a1_id, a1_tok = _create_user(client, "a1_last@example.com", "admin")
    a2_id, a2_tok = _create_user(client, "a2_last@example.com", "admin")

    # Demoting a2 succeeds while a1 remains active
    r1 = client.patch(
        f"/users/{a2_id}/role",
        json={"role": "counselor"},
        headers={"Authorization": f"Bearer {a1_tok}"},
    )
    assert r1.status_code == 200

    # Demoting a1 (now the last active admin) is rejected
    r2 = client.patch(
        f"/users/{a1_id}/role",
        json={"role": "counselor"},
        headers={"Authorization": f"Bearer {a1_tok}"},
    )
    assert r2.status_code == 400
