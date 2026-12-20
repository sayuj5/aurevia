from fastapi.testclient import TestClient


def _register_and_login(client: TestClient, email: str, password: str = "StrongPass123!") -> str:
    reg = client.post("/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 201
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return login.json()["access_token"]


def test_assessment_requires_authentication(client: TestClient):
    payload = {
        "responses": ["I am doing okay."],
        "incident_note": "",
        "language": "en",
    }
    response = client.post("/assessment", json=payload)
    assert response.status_code == 401


def test_assessment_submission(client: TestClient):
    token = _register_and_login(client, "patient1@example.com")
    payload = {
        "responses": ["I am doing okay.", "Nothing major to report."],
        "incident_note": "",
        "language": "en",
    }
    response = client.post(
        "/assessment",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert data["score"] >= 0
    assert data["tier"] in ["low", "moderate", "high", "critical"]
    assert data["is_crisis"] is False


def test_crisis_override(client: TestClient):
    token = _register_and_login(client, "patient2@example.com")
    payload = {
        "responses": ["I can't go on anymore.", "I want to end my life."],
        "incident_note": "I feel like I'm in immediate danger.",
        "language": "en",
    }
    response = client.post(
        "/assessment",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_crisis"] is True
    assert data["tier"] == "critical"
    assert data["score"] >= 85
    assert data["analysis_mode"] == "rule_based"
    assert data["ai_available"] is False
    assert "rule-based" in (data["scoring_note"] or "").lower()


def test_assessment_with_ai_service_available(client: TestClient, monkeypatch):
    from unittest.mock import AsyncMock, MagicMock
    from app.core.config import settings

    token = _register_and_login(client, "patient_ai_ok@example.com")
    monkeypatch.setattr(settings, "ai_service_url", "http://ai-service.internal:8001")
    monkeypatch.setattr(settings, "ai_service_api_key", "test-service-secret-123")

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "model": {
            "mode": "production",
            "indicators": {"sentiment_label": "NEGATIVE", "sentiment_score": 0.9},
        }
    }
    mock_post = AsyncMock(return_value=mock_resp)
    monkeypatch.setattr("app.api.assessment.httpx.AsyncClient.post", mock_post)

    response = client.post(
        "/assessment",
        json={"responses": ["Feeling overwhelmed today."], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["analysis_mode"] == "ml_inference"
    assert data["ai_available"] is True
    assert mock_post.call_args.kwargs["headers"]["X-API-Key"] == "test-service-secret-123"


def test_assessment_unavailable_when_ml_required_returns_503(client: TestClient, monkeypatch):
    from unittest.mock import AsyncMock
    import httpx
    from app.core.config import settings

    token = _register_and_login(client, "patient_ai_req@example.com")
    monkeypatch.setattr(settings, "ai_service_url", "http://ai-service.internal:8001")
    monkeypatch.setattr(settings, "ai_inference_required", True)
    monkeypatch.setattr(
        "app.api.assessment.httpx.AsyncClient.post",
        AsyncMock(side_effect=httpx.ConnectError("Connection refused")),
    )

    response = client.post(
        "/assessment",
        json={"responses": ["Need help"], "incident_note": "", "language": "en"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503
    assert "ML inference is required" in response.json()["detail"]

