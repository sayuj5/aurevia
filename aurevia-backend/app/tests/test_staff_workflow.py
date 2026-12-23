from fastapi.testclient import TestClient

from app.models.user import User
from app.tests.conftest import TestingSessionLocal


def _create_user_and_token(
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
        user_id = user.id
    finally:
        db.close()

    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return user_id, login.json()["access_token"]


def _submit_case(client: TestClient, token: str, text: str) -> dict:
    resp = client.post(
        "/assessment",
        json={"responses": [text], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    return resp.json()


def test_role_case_visibility_and_unassigned_isolation(client: TestClient):
    _, pat1_token = _create_user_and_token(client, "pat1_staff@example.com", "citizen")
    _, pat2_token = _create_user_and_token(client, "pat2_staff@example.com", "citizen")
    counselor_id, counselor_token = _create_user_and_token(client, "c1_staff@example.com", "counselor")
    doctor_id, doctor_token = _create_user_and_token(client, "d1_staff@example.com", "doctor")
    police_id, police_token = _create_user_and_token(client, "p1_staff@example.com", "police")
    _, admin_token = _create_user_and_token(client, "a1_staff@example.com", "admin")

    case1 = _submit_case(client, pat1_token, "Feeling overwhelmed.")
    case2 = _submit_case(client, pat2_token, "Need support.")

    # Unassigned cases are visible to admin, NOT to counselor/doctor/police
    admin_cases = client.get("/cases", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_cases.status_code == 200
    assert len(admin_cases.json()) == 2

    for tok in (counselor_token, doctor_token, police_token):
        r = client.get("/cases", headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200
        assert r.json() == []

    # Assign case1 -> counselor, case2 -> doctor
    assert (
        client.patch(
            f"/cases/{case1['id']}",
            json={"assigned_to": counselor_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/cases/{case2['id']}",
            json={"assigned_to": doctor_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )

    c_list = client.get("/cases", headers={"Authorization": f"Bearer {counselor_token}"}).json()
    assert [c["id"] for c in c_list] == [case1["id"]]
    assert c_list[0]["assigned_to"] == counselor_id
    assert c_list[0]["assigned_to_name"] == "c1_staff"
    assert c_list[0]["assessment_count"] == 1
    assert c_list[0]["created_at"] is not None

    d_list = client.get("/cases", headers={"Authorization": f"Bearer {doctor_token}"}).json()
    assert [c["id"] for c in d_list] == [case2["id"]]

    # Police has no assigned cases yet -> still empty, then assign case2 -> police
    assert client.get("/cases", headers={"Authorization": f"Bearer {police_token}"}).json() == []
    assert (
        client.patch(
            f"/cases/{case2['id']}",
            json={"assigned_to": police_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 200
    )
    p_list = client.get("/cases", headers={"Authorization": f"Bearer {police_token}"}).json()
    assert [c["id"] for c in p_list] == [case2["id"]]


def test_staff_list_and_assignment_authorization(client: TestClient):
    citizen_id, citizen_token = _create_user_and_token(client, "cit_assign@example.com", "citizen")
    counselor_id, counselor_token = _create_user_and_token(client, "c_assign@example.com", "counselor")
    _, admin_token = _create_user_and_token(client, "a_assign@example.com", "admin")

    case = _submit_case(client, citizen_token, "Moderate stress.")

    # Only admin can list eligible staff
    assert client.get("/users/staff", headers={"Authorization": f"Bearer {citizen_token}"}).status_code == 403
    assert client.get("/users/staff", headers={"Authorization": f"Bearer {counselor_token}"}).status_code == 403
    staff_resp = client.get("/users/staff", headers={"Authorization": f"Bearer {admin_token}"})
    assert staff_resp.status_code == 200
    staff_ids = {u["id"] for u in staff_resp.json()}
    assert counselor_id in staff_ids
    assert citizen_id not in staff_ids

    # Non-admin staff and citizens cannot assign cases
    assert (
        client.patch(
            f"/cases/{case['id']}",
            json={"assigned_to": counselor_id},
            headers={"Authorization": f"Bearer {counselor_token}"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/cases/{case['id']}",
            json={"assigned_to": counselor_id},
            headers={"Authorization": f"Bearer {citizen_token}"},
        ).status_code
        == 403
    )

    # Citizens cannot modify staff-only status field
    assert (
        client.patch(
            f"/cases/{case['id']}",
            json={"status": "closed"},
            headers={"Authorization": f"Bearer {citizen_token}"},
        ).status_code
        == 403
    )

    # Cannot assign to a citizen or nonexistent user
    assert (
        client.patch(
            f"/cases/{case['id']}",
            json={"assigned_to": citizen_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/cases/{case['id']}",
            json={"assigned_to": "nonexistent-staff-id"},
            headers={"Authorization": f"Bearer {admin_token}"},
        ).status_code
        == 400
    )

    # Admin can assign and unassign cleanly
    assigned = client.patch(
        f"/cases/{case['id']}",
        json={"assigned_to": counselor_id, "status": "in_review"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to"] == counselor_id
    assert assigned.json()["status"] == "in_review"

    unassigned = client.patch(
        f"/cases/{case['id']}",
        json={"assigned_to": ""},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["assigned_to"] is None


def test_unauthorized_case_assessment_history_denied(client: TestClient):
    _, pat_token = _create_user_and_token(client, "pat_hist_sec@example.com", "citizen")
    _, doctor_token = _create_user_and_token(client, "doc_hist_sec@example.com", "doctor")

    case = _submit_case(client, pat_token, "Private check-in.")
    resp = client.get(
        f"/cases/{case['id']}/assessments",
        headers={"Authorization": f"Bearer {doctor_token}"},
    )
    assert resp.status_code == 403
