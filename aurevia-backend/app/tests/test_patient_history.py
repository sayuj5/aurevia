from fastapi.testclient import TestClient

from app.models.user import User
from app.tests.conftest import TestingSessionLocal


def _register_and_login(client: TestClient, email: str, password: str = "StrongPass123!") -> str:
    reg = client.post("/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return login.json()["access_token"]


def _set_user_role(email: str, role: str) -> str:
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None
        user.role = role
        db.commit()
        return user.id
    finally:
        db.close()


def _submit_assessment(client: TestClient, token: str, text: str, note: str = "") -> dict:
    resp = client.post(
        "/assessment",
        json={"responses": [text], "incident_note": note, "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    return resp.json()


def test_patient_empty_history(client: TestClient):
    token = _register_and_login(client, "empty_patient@example.com")
    resp = client.get("/patient/assessments", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["items"] == []
    assert data["total"] == 0


def test_patient_assessment_history_and_detail_excludes_sensitive_fields(client: TestClient):
    token = _register_and_login(client, "hist_patient@example.com")
    created1 = _submit_assessment(client, token, "Feeling a bit stressed today.", "Need guidance")
    created2 = _submit_assessment(client, token, "Better than yesterday.")

    assert created1["assessment_id"]
    assert created2["assessment_id"]

    list_resp = client.get("/patient/assessments", headers={"Authorization": f"Bearer {token}"})
    assert list_resp.status_code == 200
    page = list_resp.json()
    assert page["total"] == 2
    assert len(page["items"]) == 2

    item = page["items"][0]
    assert "audio_path" not in item
    assert "user_id" not in item
    assert "assigned_to" not in item
    assert item["case_id"] == created1["id"]
    assert item["case_code"] == created1["code"]
    assert "created_at" in item
    assert "score" in item
    assert "tier" in item
    assert isinstance(item["responses"]["answers"], list)

    # Pagination check
    paged = client.get(
        "/patient/assessments?limit=1&offset=1",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 2
    assert len(paged.json()["items"]) == 1

    # Detail check
    detail_resp = client.get(
        f"/patient/assessments/{created1['assessment_id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["id"] == created1["assessment_id"]
    assert detail["responses"]["answers"] == ["Feeling a bit stressed today."]
    assert detail["responses"]["note"] == "Need guidance"


def test_cross_patient_access_denied(client: TestClient):
    token_a = _register_and_login(client, "patient_a@example.com")
    token_b = _register_and_login(client, "patient_b@example.com")

    created_a = _submit_assessment(client, token_a, "Private response from A.")

    # Patient B's own list must not include Patient A's assessment
    list_b = client.get("/patient/assessments", headers={"Authorization": f"Bearer {token_b}"})
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # Direct assessment detail access by Patient B is forbidden
    detail_b = client.get(
        f"/patient/assessments/{created_a['assessment_id']}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert detail_b.status_code == 403

    # Direct case assessments access by Patient B is forbidden
    case_hist_b = client.get(
        f"/cases/{created_a['id']}/assessments",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert case_hist_b.status_code == 403


def test_staff_and_admin_case_assessments_authorization(client: TestClient):
    patient_token = _register_and_login(client, "patient_staff_test@example.com")
    created = _submit_assessment(client, patient_token, "Feeling anxious about work.")
    case_id = created["id"]

    # Create counselor and admin accounts
    _register_and_login(client, "counselor_hist@example.com")
    counselor_id = _set_user_role("counselor_hist@example.com", "counselor")
    counselor_login = client.post(
        "/auth/login",
        json={"email": "counselor_hist@example.com", "password": "StrongPass123!"},
    )
    counselor_token = counselor_login.json()["access_token"]

    _register_and_login(client, "admin_hist@example.com")
    _set_user_role("admin_hist@example.com", "admin")
    admin_login = client.post(
        "/auth/login",
        json={"email": "admin_hist@example.com", "password": "StrongPass123!"},
    )
    admin_token = admin_login.json()["access_token"]

    # Unassigned counselor is denied
    unassigned_resp = client.get(
        f"/cases/{case_id}/assessments",
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert unassigned_resp.status_code == 403

    # Admin can view case assessments
    admin_resp = client.get(
        f"/cases/{case_id}/assessments",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_resp.status_code == 200
    assert admin_resp.json()["total"] == 1

    # Admin assigns case to counselor
    assign_resp = client.patch(
        f"/cases/{case_id}",
        json={"assigned_to": counselor_id},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assign_resp.status_code == 200

    # Assigned counselor can now view case assessments
    assigned_resp = client.get(
        f"/cases/{case_id}/assessments",
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert assigned_resp.status_code == 200
    assert assigned_resp.json()["total"] == 1


def test_invalid_case_and_assessment_ids_return_404(client: TestClient):
    token = _register_and_login(client, "notfound_patient@example.com")

    case_resp = client.get(
        "/cases/nonexistent-case-id/assessments",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert case_resp.status_code == 404

    detail_resp = client.get(
        "/patient/assessments/nonexistent-assessment-id",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail_resp.status_code == 404
