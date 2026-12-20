import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.models.user import User
from app.tests.conftest import TestingSessionLocal


def _create_user(email: str, role: str = "citizen", password: str = "StrongPass123!") -> tuple[str, str]:
    db = TestingSessionLocal()
    try:
        user = User(email=email, hashed_password=hash_password(password), role=role)
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(subject=user.id, role=user.role)
        return user.id, token
    finally:
        db.close()


def test_cases_unauthenticated_rejected(client: TestClient):
    res = client.get("/cases")
    assert res.status_code == 401


def test_self_registration_always_citizen(client: TestClient):
    res = client.post(
        "/auth/register",
        json={"email": "attacker@example.com", "password": "StrongPass123!", "role": "admin"},
    )
    assert res.status_code == 201
    assert res.json()["role"] == "citizen"


def test_patient_sees_only_own_cases(client: TestClient):
    _, p1_token = _create_user("p1@example.com", "citizen")
    _, p2_token = _create_user("p2@example.com", "citizen")

    r1 = client.post(
        "/assessment",
        json={"responses": ["I feel stressed"], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert r1.status_code == 200
    p1_case_id = r1.json()["id"]

    r2 = client.post(
        "/assessment",
        json={"responses": ["I feel fine"], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {p2_token}"},
    )
    assert r2.status_code == 200
    p2_case_id = r2.json()["id"]

    # Patient 1 lists cases -> sees only p1_case_id
    list_res = client.get("/cases", headers={"Authorization": f"Bearer {p1_token}"})
    assert list_res.status_code == 200
    ids = [c["id"] for c in list_res.json()]
    assert p1_case_id in ids
    assert p2_case_id not in ids

    # Patient 1 cannot fetch Patient 2's case detail
    forbidden = client.get(f"/cases/{p2_case_id}", headers={"Authorization": f"Bearer {p1_token}"})
    assert forbidden.status_code == 403


def test_counselor_sees_only_assigned_cases_and_admin_assigns(client: TestClient):
    _, patient_token = _create_user("pat@example.com", "citizen")
    counselor_id, counselor_token = _create_user("doc@example.com", "counselor")
    _, admin_token = _create_user("admin@example.com", "admin")

    r = client.post(
        "/assessment",
        json={"responses": ["Need help"], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {patient_token}"},
    )
    case_id = r.json()["id"]

    # Before assignment, counselor sees 0 cases
    before = client.get("/cases", headers={"Authorization": f"Bearer {counselor_token}"})
    assert before.status_code == 200
    assert before.json() == []

    # Counselor cannot self-assign
    self_assign = client.patch(
        f"/cases/{case_id}",
        json={"assigned_to": counselor_id},
        headers={"Authorization": f"Bearer {counselor_token}"},
    )
    assert self_assign.status_code == 403

    # Admin assigns case to counselor
    assign = client.patch(
        f"/cases/{case_id}",
        json={"assigned_to": counselor_id, "status": "in_review"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assign.status_code == 200
    assert assign.json()["assigned_to"] == counselor_id
    assert assign.json()["status"] == "in_review"

    # Now counselor sees the assigned case
    after = client.get("/cases", headers={"Authorization": f"Bearer {counselor_token}"})
    assert after.status_code == 200
    assert [c["id"] for c in after.json()] == [case_id]


def test_admin_only_user_listing_and_role_verification(client: TestClient):
    user_id, user_token = _create_user("newdoc@example.com", "citizen")
    _, admin_token = _create_user("sysadmin@example.com", "admin")

    # Citizen cannot list users or promote themselves
    assert client.get("/users", headers={"Authorization": f"Bearer {user_token}"}).status_code == 403
    assert client.patch(
        f"/users/{user_id}/role",
        json={"role": "doctor"},
        headers={"Authorization": f"Bearer {user_token}"},
    ).status_code == 403

    # Admin can verify/promote user to doctor
    promote = client.patch(
        f"/users/{user_id}/role",
        json={"role": "doctor"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "doctor"


def test_websocket_rejects_missing_or_fake_token(client: TestClient):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/some-user?token=not-a-valid-jwt"):
            pass

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws"):
            pass


def test_websocket_accepts_valid_jwt(client: TestClient):
    user_id, token = _create_user("wsuser@example.com", "citizen")
    with client.websocket_connect(f"/api/v1/ws/{user_id}?token={token}") as ws:
        ws.send_text("hello")
        ack = ws.receive_json()
        assert ack["type"] == "ack"
        assert ack["content"] == "hello"


def test_readiness_endpoint_reports_db_and_redis(client: TestClient):
    res = client.get("/ready")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ready"
    assert data["database"] == "connected"
    assert data["redis"] in ("disabled", "unavailable", "connected")


def test_production_config_rejects_weak_secret():
    valid_pg = "postgresql://postgres:postgres@localhost:5432/aurevia"

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            environment="production",
            database_url=valid_pg,
            secret_key="insecure-dev-key-change-me",
            cors_origins="https://aurevia.example.com",
        )

    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(
            environment="production",
            database_url=valid_pg,
            secret_key="a" * 40,
            cors_origins="*",
        )

    with pytest.raises(ValueError, match="must not be empty"):
        Settings(
            environment="production",
            database_url=valid_pg,
            secret_key="a" * 40,
            cors_origins="   ",
        )


def test_production_config_database_url_validation():
    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            environment="production",
            database_url="sqlite:///./aurevia.db",
            secret_key="a" * 40,
            cors_origins="https://aurevia.example.com",
        )

    s_pg = Settings(
        environment="production",
        database_url="postgresql://user:pass@host:5432/aurevia",
        secret_key="a" * 40,
        cors_origins="https://aurevia.example.com",
    )
    assert s_pg.database_url.startswith("postgresql://")

    s_psycopg = Settings(
        environment="production",
        database_url="postgresql+psycopg2://user:pass@host:5432/aurevia",
        secret_key="a" * 40,
        cors_origins="https://aurevia.example.com",
    )
    assert s_psycopg.database_url.startswith("postgresql+psycopg2://")

    s_norm = Settings(
        environment="production",
        database_url="postgres://user:pass@host:5432/aurevia",
        secret_key="a" * 40,
        cors_origins="https://aurevia.example.com",
    )
    assert s_norm.database_url.startswith("postgresql://")
