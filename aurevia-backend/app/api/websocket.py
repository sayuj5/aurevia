import asyncio
from contextlib import contextmanager
import json
import logging
from typing import Dict, Iterable, Optional, Set

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.cache.redis_client import redis_manager
from app.core.security import decode_access_token
from app.db.database import SessionLocal, get_db
from app.models.case import Case
from app.models.chat import ChatSession
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter()

_STAFF_ROLES = {"counselor", "doctor", "police"}
_SENSITIVE_CASE_EVENT_TYPES = {"RISK_ESCALATION", "EMERGENCY_ALERT"}


@contextmanager
def _db_session_scope():
    """Open a DB session, respecting FastAPI dependency overrides during tests."""
    from app.main import app

    override = app.dependency_overrides.get(get_db)
    if override is not None:
        gen = override()
        db = next(gen)
        try:
            yield db
        finally:
            try:
                next(gen)
            except StopIteration:
                pass
    else:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()


def _is_sensitive_case_event(message: dict) -> bool:
    if not isinstance(message, dict):
        return False
    if message.get("type") in _SENSITIVE_CASE_EVENT_TYPES:
        return True
    payload = message.get("payload")
    return isinstance(payload, dict) and "caseId" in payload


def _get_authorized_recipients_for_case(
    candidate_user_ids: Iterable[str],
    case_id: Optional[str],
    sender_id: Optional[str] = None,
) -> Set[str]:
    """
    Authorize which connected user IDs may receive a case-related event or message.
    Derives user role and case ownership/assignment strictly from the database.
    If sender_id is provided, verifies the sender is also authorized for the case.
    Fails closed (returns empty set) on missing caseId, missing case, unauthorized sender, or DB error.
    """
    candidate_ids = [uid for uid in candidate_user_ids if uid]
    if not candidate_ids or not case_id or not isinstance(case_id, str):
        return set()

    try:
        with _db_session_scope() as db:
            case_obj = db.query(Case).filter(Case.id == case_id).first()
            if case_obj is None:
                return set()

            if sender_id is not None:
                sender = db.query(User).filter(User.id == sender_id).first()
                if sender is None or not _is_user_authorized_for_case(sender, case_obj):
                    return set()

            users = db.query(User).filter(User.id.in_(candidate_ids)).all()
            return {
                user.id
                for user in users
                if _is_user_authorized_for_case(user, case_obj)
            }
    except Exception as exc:
        logger.error("WebSocket event authorization DB lookup failed (%s); failing closed.", type(exc).__name__)
        return set()


def _is_user_authorized_for_case(user: User, case_obj: Case) -> bool:
    if not user.is_active or user.must_change_password:
        return False
    if user.role == "admin":
        return True
    if user.role in _STAFF_ROLES and case_obj.assigned_to == user.id:
        return True
    if user.role == "citizen" and case_obj.user_id == user.id:
        return True
    return False


def _get_authorized_recipients_for_session(
    candidate_user_ids: Iterable[str],
    session_id: Optional[str],
    sender_id: Optional[str],
) -> Set[str]:
    """
    Authorize private chat session message delivery.
    Only the verified ChatSession owner may send/receive messages for that session.
    Fails closed on any missing data or DB error.
    """
    candidate_ids = {uid for uid in candidate_user_ids if uid}
    if not candidate_ids or not session_id or not isinstance(session_id, str) or not sender_id:
        return set()

    try:
        with _db_session_scope() as db:
            session_obj = db.query(ChatSession).filter(ChatSession.id == session_id).first()
            if session_obj is None or session_obj.user_id != sender_id:
                return set()
            return {session_obj.user_id} if session_obj.user_id in candidate_ids else set()
    except Exception as exc:
        logger.error("WebSocket session authorization DB lookup failed (%s); failing closed.", type(exc).__name__)
        return set()


def _authorize_sender_for_conversation(
    sender_id: str,
    case_id: Optional[str],
    session_id: Optional[str],
) -> bool:
    """Verify against the DB that sender_id is an authorized participant of case_id or session_id."""
    if case_id and isinstance(case_id, str):
        return bool(_get_authorized_recipients_for_case([sender_id], case_id, sender_id=sender_id))
    if session_id and isinstance(session_id, str):
        return bool(_get_authorized_recipients_for_session([sender_id], session_id, sender_id=sender_id))
    return False


def _on_background_task_done(task: asyncio.Task) -> None:
    try:
        exc = task.exception()
    except asyncio.CancelledError:
        return
    if exc is not None:
        logger.warning("WebSocket background task failed: %s", type(exc).__name__)


def _extract_ws_token(websocket: WebSocket) -> Optional[str]:
    """Extract JWT from query param ?token=... or Authorization: Bearer ... header."""
    token = websocket.query_params.get("token")
    if token:
        return token.strip()
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


async def verify_token_and_get_user_id(token: Optional[str], db: Session) -> Optional[str]:
    """Verify JWT signature/expiry and confirm the user exists and is active in the database."""
    if not token:
        return None
    user_id = decode_access_token(token)
    if not user_id:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active or user.must_change_password:
        return None
    return user.id


async def get_current_user_id(
    websocket: WebSocket,
    db: Session = Depends(get_db),
) -> str:
    """Validate JWT auth before accepting the WebSocket connection."""
    token = _extract_ws_token(websocket)
    user_id = await verify_token_and_get_user_id(token, db)
    if not user_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        raise WebSocketDisconnect(code=status.WS_1008_POLICY_VIOLATION)
    return user_id

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self._lock = asyncio.Lock()
        self.pubsub_task = None  # Background task for Redis listener

    async def connect(self, websocket: WebSocket, user_id: str) -> None:
        await websocket.accept()
        async with self._lock:
            # Close any existing connection for this user first
            existing = self.active_connections.get(user_id)
            if existing:
                await existing.close(code=status.WS_1000_NORMAL_CLOSURE)
            self.active_connections[user_id] = websocket
        logger.info("User %s connected. Total active locally: %d", user_id, len(self.active_connections))

        # Start listening to Redis only if Redis is configured & connected
        if (self.pubsub_task is None or self.pubsub_task.done()) and redis_manager.is_connected:
            self.pubsub_task = asyncio.create_task(self.listen_to_redis())
            self.pubsub_task.add_done_callback(_on_background_task_done)

    async def disconnect(self, user_id: str) -> None:
        async with self._lock:
            self.active_connections.pop(user_id, None)
        logger.info("User %s disconnected.", user_id)

    async def send_personal_message(self, message: dict, user_id: str) -> None:
        websocket = self.active_connections.get(user_id)
        if websocket:
            await websocket.send_json(message)

    async def broadcast_local(self, message: dict, exclude: str | None = None) -> None:
        async with self._lock:
            candidates = [
                (uid, ws)
                for uid, ws in self.active_connections.items()
                if uid != exclude
            ]

        if not candidates or not isinstance(message, dict):
            return

        candidate_ids = [uid for uid, _ in candidates]
        msg_type = message.get("type")

        if _is_sensitive_case_event(message):
            payload = message.get("payload") if isinstance(message.get("payload"), dict) else {}
            case_id = payload.get("caseId")
            allowed_ids = _get_authorized_recipients_for_case(candidate_ids, case_id)
            targets = [(uid, ws) for uid, ws in candidates if uid in allowed_ids]
        elif msg_type == "message":
            sender_id = message.get("from")
            case_id = message.get("caseId")
            session_id = message.get("sessionId")
            if case_id:
                allowed_ids = _get_authorized_recipients_for_case(
                    candidate_ids, case_id, sender_id=sender_id
                )
            elif session_id:
                allowed_ids = _get_authorized_recipients_for_session(
                    candidate_ids, session_id, sender_id=sender_id
                )
            else:
                allowed_ids = set()
            targets = [(uid, ws) for uid, ws in candidates if uid in allowed_ids]
        else:
            # Default-deny: never broadcast unrecognized or unscoped messages globally
            targets = []

        if not targets:
            return

        dead_connections = []

        async def _send(uid: str, ws: WebSocket):
            try:
                await ws.send_json(message)
            except Exception:
                logger.warning("Failed to send to %s, marking for cleanup", uid)
                dead_connections.append(uid)

        await asyncio.gather(*[_send(uid, ws) for uid, ws in targets])

        for uid in dead_connections:
            await self.disconnect(uid)

    # --- REDIS INTEGRATION (optional, falls back to local broadcast) ---
    async def broadcast_to_redis(self, message: dict):
        """Publish message to Redis channel if connected, else broadcast locally."""
        try:
            client = await redis_manager.get_client()
            if client is not None:
                await client.publish("aurevia_global_chat", json.dumps(message))
                return
        except Exception as e:
            logger.warning("Failed to publish to Redis (%s); using local broadcast.", type(e).__name__)
        await self.broadcast_local(message)

    async def listen_to_redis(self):
        """Listen to Redis channel and broadcast to local connections."""
        try:
            client = await redis_manager.get_client()
            if client is None:
                return
            pubsub = client.pubsub()
            await pubsub.subscribe("aurevia_global_chat")
            
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = json.loads(message["data"])
                    await self.broadcast_local(data)
        except Exception as e:
            logger.warning("Redis PubSub listener stopped: %s", type(e).__name__)


manager = ConnectionManager()
MAX_MESSAGE_LENGTH = 2000

async def _handle_websocket_session(websocket: WebSocket, authenticated_user_id: str) -> None:
    await manager.connect(websocket, authenticated_user_id)
    try:
        while True:
            data = await websocket.receive_text()
            if len(data) > MAX_MESSAGE_LENGTH:
                await websocket.send_json({"type": "error", "detail": "Message too long"})
                continue

            # Parse structured private message envelopes; plain-text keepalives are acked locally only
            parsed = None
            if data.lstrip().startswith("{"):
                try:
                    parsed = json.loads(data)
                except json.JSONDecodeError:
                    await websocket.send_json({"type": "error", "detail": "Malformed message payload."})
                    continue

            if isinstance(parsed, dict):
                payload_obj = parsed.get("payload") if isinstance(parsed.get("payload"), dict) else {}
                case_id = parsed.get("caseId") or payload_obj.get("caseId")
                session_id = parsed.get("sessionId") or payload_obj.get("sessionId")
                content = parsed.get("content") if isinstance(parsed.get("content"), str) else payload_obj.get("content")

                if not content or not isinstance(content, str):
                    await websocket.send_json({"type": "error", "detail": "Message content is required."})
                    continue

                if not _authorize_sender_for_conversation(authenticated_user_id, case_id, session_id):
                    await websocket.send_json(
                        {"type": "error", "detail": "Unauthorized or missing conversation identifier."}
                    )
                    continue

                # Construct outbound message strictly using verified authenticated_user_id
                outbound: dict = {
                    "type": "message",
                    "from": authenticated_user_id,
                    "content": content,
                }
                if case_id:
                    outbound["caseId"] = case_id
                elif session_id:
                    outbound["sessionId"] = session_id

                await manager.send_personal_message(
                    {"type": "ack", "content": content}, authenticated_user_id
                )
                await manager.broadcast_to_redis(outbound)
            else:
                # Non-JSON plain text (e.g. ping/keepalive): ack to sender only, never broadcast
                await manager.send_personal_message(
                    {"type": "ack", "content": data}, authenticated_user_id
                )
    except WebSocketDisconnect:
        await manager.disconnect(authenticated_user_id)


@router.websocket("/ws")
async def websocket_endpoint_base(
    websocket: WebSocket,
    authenticated_user_id: str = Depends(get_current_user_id),
):
    await _handle_websocket_session(websocket, authenticated_user_id)


@router.websocket("/ws/{path_user_id}")
async def websocket_endpoint_with_id(
    websocket: WebSocket,
    path_user_id: str,
    authenticated_user_id: str = Depends(get_current_user_id),
):
    if path_user_id != authenticated_user_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await _handle_websocket_session(websocket, authenticated_user_id)