from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.case import Alert, Case
from app.models.user import User
from app.schemas.case import AlertPage, AlertResponse, AlertUpdate
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/alerts", tags=["alerts"])

_STAFF_ROLES = {"counselor", "doctor", "police"}
_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"acknowledged", "resolved"},
    "acknowledged": {"resolved"},
    "resolved": set(),
}


def _assert_staff_alert_access(alert: Alert, current_user: User) -> None:
    if current_user.role == "admin":
        return
    if current_user.role in _STAFF_ROLES and alert.case_ref and alert.case_ref.assigned_to == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this alert.",
    )


def _to_alert_response(alert: Alert) -> AlertResponse:
    return AlertResponse(
        id=alert.id,
        case_id=alert.case_id,
        case_code=alert.case_ref.code if alert.case_ref else None,
        assessment_id=alert.assessment_id,
        tier=alert.tier,
        status=alert.status,
        message=alert.message,
        is_read=alert.is_read,
        acknowledged_by=alert.acknowledged_by,
        acknowledged_at=alert.acknowledged_at,
        resolved_by=alert.resolved_by,
        resolved_at=alert.resolved_at,
        created_at=alert.created_at,
    )


@router.get("", response_model=AlertPage)
def list_alerts(
    alert_status: str | None = Query(default=None, alias="status"),
    tier: str | None = Query(default=None),
    case_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin" and current_user.role not in _STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff or admin authorization required to view alerts.",
        )

    query = db.query(Alert).join(Case, Alert.case_id == Case.id)
    if current_user.role in _STAFF_ROLES:
        query = query.filter(Case.assigned_to == current_user.id)

    if alert_status:
        query = query.filter(Alert.status == alert_status)
    if tier:
        query = query.filter(Alert.tier == tier)
    if case_id:
        query = query.filter(Alert.case_id == case_id)

    total = query.count()
    rows = (
        query.options(joinedload(Alert.case_ref))
        .order_by(Alert.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return AlertPage(
        items=[_to_alert_response(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{alert_id}", response_model=AlertResponse)
def get_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = (
        db.query(Alert)
        .options(joinedload(Alert.case_ref))
        .filter(Alert.id == alert_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    _assert_staff_alert_access(alert, current_user)
    return _to_alert_response(alert)


@router.patch("/{alert_id}", response_model=AlertResponse)
def update_alert(
    alert_id: str,
    payload: AlertUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = (
        db.query(Alert)
        .options(joinedload(Alert.case_ref))
        .filter(Alert.id == alert_id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    _assert_staff_alert_access(alert, current_user)

    allowed_next = _ALLOWED_TRANSITIONS.get(alert.status, set())
    if payload.status not in allowed_next:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot transition alert from '{alert.status}' to '{payload.status}'.",
        )

    now = datetime.now(timezone.utc)
    previous_status = alert.status
    alert.status = payload.status
    alert.is_read = True

    if payload.status == "acknowledged":
        alert.acknowledged_by = current_user.id
        alert.acknowledged_at = now
    elif payload.status == "resolved":
        if not alert.acknowledged_by:
            alert.acknowledged_by = current_user.id
            alert.acknowledged_at = now
        alert.resolved_by = current_user.id
        alert.resolved_at = now

    record_audit_event(
        db,
        actor_id=current_user.id,
        action=f"alert.{payload.status}",
        target_type="alert",
        target_id=alert.id,
        details={
            "case_id": alert.case_id,
            "previous_status": previous_status,
            "new_status": payload.status,
        },
    )
    db.commit()
    db.refresh(alert)
    return _to_alert_response(alert)
