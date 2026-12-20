import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.websocket import ConnectionManager, manager
from app.core.security import create_access_token, hash_password
from app.models.case import Case
from app.models.user import User
from app.tests.conftest import TestingSessionLocal


def _seed_user(email: str, role: str) -> tuple[str, str]:
    db = TestingSessionLocal()
    try:
        user = User(email=email, hashed_password=hash_password("StrongPass123!"), role=role)
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(subject=user.id, role=user.role)
        return user.id, token
    finally:
        db.close()


def _seed_case(owner_id: str, code: str, assigned_to: str | None = None) -> str:
    db = TestingSessionLocal()
    try:
        case_obj = Case(user_id=owner_id, code=code, district="Mumbai", assigned_to=assigned_to)
        db.add(case_obj)
        db.commit()
        db.refresh(case_obj)
        return case_obj.id
    finally:
        db.close()


def _risk_event(case_id: str) -> dict:
    return {
        "type": "RISK_ESCALATION",
        "payload": {"caseId": case_id, "score": 91, "tier": "critical"},
    }


def _mock_ws() -> AsyncMock:
    ws = AsyncMock()
    ws.accept = AsyncMock()
    ws.close = AsyncMock()
    ws.send_json = AsyncMock()
    return ws


@pytest.mark.asyncio
async def test_admin_and_assigned_staff_receive_risk_event_while_unassigned_filtered(client: TestClient):
    admin_id, _ = _seed_user("admin_ws@example.com", "admin")
    assigned_counselor_id, _ = _seed_user("counselor_ok@example.com", "counselor")
    unassigned_counselor_id, _ = _seed_user("counselor_no@example.com", "counselor")
    assigned_doctor_id, _ = _seed_user("doctor_ok@example.com", "doctor")
    assigned_police_id, _ = _seed_user("police_ok@example.com", "police")
    owner_id, _ = _seed_user("owner_pat@example.com", "citizen")
    other_citizen_id, _ = _seed_user("other_pat@example.com", "citizen")

    case_counselor = _seed_case(owner_id, "AV-1001", assigned_to=assigned_counselor_id)
    case_doctor = _seed_case(owner_id, "AV-1002", assigned_to=assigned_doctor_id)
    case_police = _seed_case(owner_id, "AV-1003", assigned_to=assigned_police_id)

    cm = ConnectionManager()
    sockets = {
        admin_id: _mock_ws(),
        assigned_counselor_id: _mock_ws(),
        unassigned_counselor_id: _mock_ws(),
        assigned_doctor_id: _mock_ws(),
        assigned_police_id: _mock_ws(),
        owner_id: _mock_ws(),
        other_citizen_id: _mock_ws(),
    }
    for uid, ws in sockets.items():
        await cm.connect(ws, uid)

    # 1. Case assigned to counselor -> admin, assigned counselor, and owner receive; others do not
    await cm.broadcast_local(_risk_event(case_counselor))
    sockets[admin_id].send_json.assert_awaited_once()
    sockets[assigned_counselor_id].send_json.assert_awaited_once()
    sockets[owner_id].send_json.assert_awaited_once()
    sockets[unassigned_counselor_id].send_json.assert_not_awaited()
    sockets[assigned_doctor_id].send_json.assert_not_awaited()
    sockets[assigned_police_id].send_json.assert_not_awaited()
    sockets[other_citizen_id].send_json.assert_not_awaited()

    for ws in sockets.values():
        ws.send_json.reset_mock()

    # 2. Case assigned to doctor -> assigned doctor receives
    await cm.broadcast_local(_risk_event(case_doctor))
    sockets[assigned_doctor_id].send_json.assert_awaited_once()
    sockets[unassigned_counselor_id].send_json.assert_not_awaited()
    sockets[other_citizen_id].send_json.assert_not_awaited()

    for ws in sockets.values():
        ws.send_json.reset_mock()

    # 3. Case assigned to police -> assigned police receives
    await cm.broadcast_local(_risk_event(case_police))
    sockets[assigned_police_id].send_json.assert_awaited_once()
    sockets[unassigned_counselor_id].send_json.assert_not_awaited()
    sockets[other_citizen_id].send_json.assert_not_awaited()


def test_unauthenticated_and_forged_client_user_id_or_role_rejected(client: TestClient):
    owner_id, _ = _seed_user("owner2@example.com", "citizen")
    other_id, other_token = _seed_user("other2@example.com", "citizen")
    admin_id, _ = _seed_user("admin2@example.com", "admin")

    # Invalid / missing token
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/ws/{admin_id}?token=invalid-jwt"):
            pass

    # Valid citizen token trying to connect under admin's path user_id
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/ws/{admin_id}?token={other_token}"):
            pass

    # Forged role in JWT cannot bypass DB role check
    forged_role_token = create_access_token(subject=other_id, role="admin")
    case_id = _seed_case(owner_id, "AV-2001")

    with client.websocket_connect(f"/api/v1/ws/{other_id}?token={forged_role_token}") as ws:
        # Even though JWT claims role="admin", DB role is "citizen" and case belongs to owner_id
        asyncio.run(manager.broadcast_local(_risk_event(case_id)))
        ws.send_text("ping")
        ack = ws.receive_json()
        # First message received is the ack to "ping", never the unauthorized RISK_ESCALATION
        assert ack["type"] == "ack"


@pytest.mark.asyncio
async def test_redis_pubsub_filters_unauthorized_recipients(client: TestClient):
    admin_id, _ = _seed_user("admin_redis@example.com", "admin")
    assigned_id, _ = _seed_user("doc_redis@example.com", "counselor")
    unassigned_id, _ = _seed_user("other_doc_redis@example.com", "counselor")
    owner_id, _ = _seed_user("pat_redis@example.com", "citizen")
    case_id = _seed_case(owner_id, "AV-3001", assigned_to=assigned_id)

    cm = ConnectionManager()
    ws_admin = _mock_ws()
    ws_assigned = _mock_ws()
    ws_unassigned = _mock_ws()
    await cm.connect(ws_admin, admin_id)
    await cm.connect(ws_assigned, assigned_id)
    await cm.connect(ws_unassigned, unassigned_id)

    event = _risk_event(case_id)

    async def fake_listen():
        yield {"type": "message", "data": json.dumps(event)}

    mock_pubsub = MagicMock()
    mock_pubsub.subscribe = AsyncMock()
    mock_pubsub.listen = fake_listen

    mock_redis_client = MagicMock()
    mock_redis_client.pubsub.return_value = mock_pubsub

    with patch("app.api.websocket.redis_manager.get_client", AsyncMock(return_value=mock_redis_client)):
        await cm.listen_to_redis()

    ws_admin.send_json.assert_awaited_once_with(event)
    ws_assigned.send_json.assert_awaited_once_with(event)
    ws_unassigned.send_json.assert_not_awaited()


@pytest.mark.asyncio
async def test_db_lookup_failure_fails_closed(client: TestClient):
    admin_id, _ = _seed_user("admin_fail@example.com", "admin")
    owner_id, _ = _seed_user("pat_fail@example.com", "citizen")
    case_id = _seed_case(owner_id, "AV-4001")

    cm = ConnectionManager()
    ws_admin = _mock_ws()
    ws_owner = _mock_ws()
    await cm.connect(ws_admin, admin_id)
    await cm.connect(ws_owner, owner_id)

    with patch("app.api.websocket._db_session_scope", side_effect=RuntimeError("DB connection lost")):
        await cm.broadcast_local(_risk_event(case_id))

    ws_admin.send_json.assert_not_awaited()
    ws_owner.send_json.assert_not_awaited()


@pytest.mark.asyncio
async def test_private_message_delivered_only_to_authorized_case_participants(client: TestClient):
    owner_id, owner_token = _seed_user("pm_owner@example.com", "citizen")
    other_citizen_id, _ = _seed_user("pm_other@example.com", "citizen")
    assigned_staff_id, _ = _seed_user("pm_staff_ok@example.com", "counselor")
    unassigned_staff_id, _ = _seed_user("pm_staff_no@example.com", "counselor")
    admin_id, _ = _seed_user("pm_admin@example.com", "admin")

    case_id = _seed_case(owner_id, "AV-5001", assigned_to=assigned_staff_id)

    ws_owner = _mock_ws()
    ws_other_citizen = _mock_ws()
    ws_assigned_staff = _mock_ws()
    ws_unassigned_staff = _mock_ws()
    ws_admin = _mock_ws()

    cm = ConnectionManager()
    await cm.connect(ws_owner, owner_id)
    await cm.connect(ws_other_citizen, other_citizen_id)
    await cm.connect(ws_assigned_staff, assigned_staff_id)
    await cm.connect(ws_unassigned_staff, unassigned_staff_id)
    await cm.connect(ws_admin, admin_id)

    msg = {
        "type": "message",
        "from": owner_id,
        "caseId": case_id,
        "content": "Private check-in message",
    }
    await cm.broadcast_local(msg)

    ws_owner.send_json.assert_awaited_once_with(msg)
    ws_assigned_staff.send_json.assert_awaited_once_with(msg)
    ws_admin.send_json.assert_awaited_once_with(msg)
    ws_other_citizen.send_json.assert_not_awaited()
    ws_unassigned_staff.send_json.assert_not_awaited()


def test_private_message_rejects_missing_invalid_or_forged_conversation(client: TestClient):
    owner_id, owner_token = _seed_user("pm_owner2@example.com", "citizen")
    attacker_id, attacker_token = _seed_user("pm_attacker@example.com", "citizen")
    case_id = _seed_case(owner_id, "AV-5002")

    with client.websocket_connect(f"/api/v1/ws/{attacker_id}?token={attacker_token}") as ws:
        # 1. Missing conversation identifier -> error
        ws.send_text(json.dumps({"type": "message", "content": "Unscoped secret"}))
        err1 = ws.receive_json()
        assert err1["type"] == "error"

        # 2. Nonexistent caseId -> error
        ws.send_text(json.dumps({"type": "message", "caseId": "nonexistent-case", "content": "Hi"}))
        err2 = ws.receive_json()
        assert err2["type"] == "error"

        # 3. Attacker trying to message another citizen's case with forged sender/role -> error
        ws.send_text(
            json.dumps(
                {
                    "type": "message",
                    "from": owner_id,
                    "role": "admin",
                    "caseId": case_id,
                    "content": "Forged access",
                }
            )
        )
        err3 = ws.receive_json()
        assert err3["type"] == "error"


def test_authorized_citizen_sends_private_message_with_forged_from_overwritten(client: TestClient):
    owner_id, owner_token = _seed_user("pm_owner3@example.com", "citizen")
    other_id, _ = _seed_user("pm_other3@example.com", "citizen")
    case_id = _seed_case(owner_id, "AV-5003")

    with patch("app.api.websocket.manager.broadcast_to_redis", new_callable=AsyncMock) as mock_bcast:
        with client.websocket_connect(f"/api/v1/ws/{owner_id}?token={owner_token}") as ws:
            ws.send_text(
                json.dumps(
                    {
                        "type": "message",
                        "from": other_id,
                        "role": "admin",
                        "caseId": case_id,
                        "content": "Hello doctor",
                    }
                )
            )
            ack = ws.receive_json()
            assert ack["type"] == "ack"
            assert ack["content"] == "Hello doctor"

        mock_bcast.assert_awaited_once()
        sent_payload = mock_bcast.call_args.args[0]
        assert sent_payload["from"] == owner_id
        assert sent_payload["caseId"] == case_id


@pytest.mark.asyncio
async def test_redis_private_message_enforces_authorization_and_fails_closed(client: TestClient):
    owner_id, _ = _seed_user("pm_r_owner@example.com", "citizen")
    other_id, _ = _seed_user("pm_r_other@example.com", "citizen")
    assigned_id, _ = _seed_user("pm_r_staff@example.com", "counselor")
    unassigned_id, _ = _seed_user("pm_r_unassigned@example.com", "counselor")
    case_id = _seed_case(owner_id, "AV-5004", assigned_to=assigned_id)

    cm = ConnectionManager()
    ws_owner = _mock_ws()
    ws_other = _mock_ws()
    ws_assigned = _mock_ws()
    ws_unassigned = _mock_ws()
    await cm.connect(ws_owner, owner_id)
    await cm.connect(ws_other, other_id)
    await cm.connect(ws_assigned, assigned_id)
    await cm.connect(ws_unassigned, unassigned_id)

    # 1. Legitimate Redis-distributed message -> only owner and assigned staff receive
    valid_msg = {"type": "message", "from": owner_id, "caseId": case_id, "content": "Update"}
    # 2. Forged sender in Redis (other_id is not participant of case_id) -> nobody receives
    forged_msg = {"type": "message", "from": other_id, "caseId": case_id, "content": "Spoof"}
    # 3. Unscoped message in Redis -> nobody receives
    unscoped_msg = {"type": "message", "from": owner_id, "content": "Global leak"}

    async def fake_listen():
        yield {"type": "message", "data": json.dumps(valid_msg)}
        yield {"type": "message", "data": json.dumps(forged_msg)}
        yield {"type": "message", "data": json.dumps(unscoped_msg)}

    mock_pubsub = MagicMock()
    mock_pubsub.subscribe = AsyncMock()
    mock_pubsub.listen = fake_listen

    mock_redis = MagicMock()
    mock_redis.pubsub.return_value = mock_pubsub

    with patch("app.api.websocket.redis_manager.get_client", AsyncMock(return_value=mock_redis)):
        await cm.listen_to_redis()

    ws_owner.send_json.assert_awaited_once_with(valid_msg)
    ws_assigned.send_json.assert_awaited_once_with(valid_msg)
    ws_other.send_json.assert_not_awaited()
    ws_unassigned.send_json.assert_not_awaited()

    # DB failure during private message delivery -> fails closed
    ws_owner.send_json.reset_mock()
    ws_assigned.send_json.reset_mock()
    with patch("app.api.websocket._db_session_scope", side_effect=RuntimeError("DB down")):
        await cm.broadcast_local(valid_msg)
    ws_owner.send_json.assert_not_awaited()
    ws_assigned.send_json.assert_not_awaited()

