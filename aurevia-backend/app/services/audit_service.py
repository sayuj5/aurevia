from typing import Any
from sqlalchemy.orm import Session

from app.models.audit import AuditLog

_FORBIDDEN_AUDIT_KEYS = {
    "password",
    "hashed_password",
    "temporary_password",
    "current_password",
    "new_password",
    "token",
    "access_token",
    "refresh_token",
    "secret",
    "api_key",
    "content",
    "responses",
    "audio_path",
    "note_content",
}


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, dict):
        return _sanitize_details(value)
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _sanitize_details(details: dict[str, Any] | None) -> dict[str, Any]:
    if not details or not isinstance(details, dict):
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in details.items():
        key_str = str(key)
        if key_str.lower() in _FORBIDDEN_AUDIT_KEYS:
            continue
        sanitized[key_str] = _sanitize_value(value)
    return sanitized


def record_audit_event(
    db: Session,
    *,
    actor_id: str | None,
    action: str,
    target_type: str,
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """
    Append an audit record to the current database transaction.
    Caller commits the transaction so the action and its audit log are atomic.
    """
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details=_sanitize_details(details),
    )
    db.add(entry)
    return entry
