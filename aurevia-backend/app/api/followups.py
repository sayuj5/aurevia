from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.case import Case, FollowUp
from app.models.user import User
from app.schemas.case import FollowUpCreate, FollowUpOut, FollowUpPage, FollowUpUpdate
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/followups", tags=["followups"])

_STAFF_ROLES = {"counselor", "doctor", "police"}
_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "scheduled": {"completed", "cancelled", "missed"},
    "pending": {"scheduled", "completed", "cancelled", "missed"},
    "missed": {"scheduled", "completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


def _normalize_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _assert_staff_case_access(case_obj: Case, current_user: User) -> None:
    if current_user.role == "admin":
        return
    if current_user.role in _STAFF_ROLES and case_obj.assigned_to == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to manage follow-ups for this case.",
    )


def _to_followup_out(item: FollowUp) -> FollowUpOut:
    creator_name = (
        (item.creator.display_name or item.creator.email)
        if item.creator
        else None
    )
    return FollowUpOut(
        id=item.id,
        case_id=item.case_id,
        case_code=item.case_ref.code if item.case_ref else None,
        created_by=item.created_by,
        created_by_name=creator_name,
        scheduled_for=item.scheduled_for,
        status=item.status,
        notes=item.notes,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("", response_model=FollowUpPage)
def list_followups(
    followup_status: str | None = Query(default=None, alias="status"),
    due_before: datetime | None = Query(default=None),
    due_after: datetime | None = Query(default=None),
    case_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin" and current_user.role not in _STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff or admin authorization required to view follow-ups.",
        )

    query = db.query(FollowUp).join(Case, FollowUp.case_id == Case.id)
    if current_user.role in _STAFF_ROLES:
        query = query.filter(Case.assigned_to == current_user.id)

    if followup_status:
        query = query.filter(FollowUp.status == followup_status)
    if due_before:
        query = query.filter(FollowUp.scheduled_for <= due_before)
    if due_after:
        query = query.filter(FollowUp.scheduled_for >= due_after)
    if case_id:
        query = query.filter(FollowUp.case_id == case_id)

    total = query.count()
    rows = (
        query.options(joinedload(FollowUp.case_ref), joinedload(FollowUp.creator))
        .order_by(FollowUp.scheduled_for.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return FollowUpPage(
        items=[_to_followup_out(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=FollowUpOut, status_code=status.HTTP_201_CREATED)
def create_followup(
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "admin" and current_user.role not in _STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff or admin authorization required to schedule follow-ups.",
        )

    case_obj = db.query(Case).filter(Case.id == payload.case_id).first()
    if not case_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    _assert_staff_case_access(case_obj, current_user)

    scheduled_utc = _normalize_utc(payload.scheduled_for)
    if scheduled_utc < datetime.now(timezone.utc) - timedelta(minutes=5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Follow-up scheduled time cannot be in the past.",
        )

    followup = FollowUp(
        case_id=case_obj.id,
        created_by=current_user.id,
        scheduled_for=scheduled_utc,
        status="scheduled",
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(followup)
    db.flush()
    record_audit_event(
        db,
        actor_id=current_user.id,
        action="followup.created",
        target_type="followup",
        target_id=followup.id,
        details={"case_id": case_obj.id, "status": "scheduled"},
    )
    db.commit()
    db.refresh(followup)
    followup = (
        db.query(FollowUp)
        .options(joinedload(FollowUp.case_ref), joinedload(FollowUp.creator))
        .filter(FollowUp.id == followup.id)
        .first()
    )
    return _to_followup_out(followup)


@router.get("/{followup_id}", response_model=FollowUpOut)
def get_followup(
    followup_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = (
        db.query(FollowUp)
        .options(joinedload(FollowUp.case_ref), joinedload(FollowUp.creator))
        .filter(FollowUp.id == followup_id)
        .first()
    )
    if not item or not item.case_ref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found.")
    _assert_staff_case_access(item.case_ref, current_user)
    return _to_followup_out(item)


@router.patch("/{followup_id}", response_model=FollowUpOut)
def update_followup(
    followup_id: str,
    payload: FollowUpUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = (
        db.query(FollowUp)
        .options(joinedload(FollowUp.case_ref), joinedload(FollowUp.creator))
        .filter(FollowUp.id == followup_id)
        .first()
    )
    if not item or not item.case_ref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found.")
    _assert_staff_case_access(item.case_ref, current_user)

    previous_status = item.status
    if payload.status is not None and payload.status != item.status:
        allowed = _ALLOWED_TRANSITIONS.get(item.status, set())
        if payload.status not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot transition follow-up from '{item.status}' to '{payload.status}'.",
            )
        item.status = payload.status

    if payload.scheduled_for is not None:
        scheduled_utc = _normalize_utc(payload.scheduled_for)
        if scheduled_utc < datetime.now(timezone.utc) - timedelta(minutes=5):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Follow-up scheduled time cannot be in the past.",
            )
        item.scheduled_for = scheduled_utc

    if payload.notes is not None:
        item.notes = payload.notes.strip() if payload.notes else None

    action_name = (
        f"followup.{item.status}"
        if item.status in {"completed", "cancelled", "missed"} and item.status != previous_status
        else "followup.updated"
    )
    record_audit_event(
        db,
        actor_id=current_user.id,
        action=action_name,
        target_type="followup",
        target_id=item.id,
        details={
            "case_id": item.case_id,
            "previous_status": previous_status,
            "new_status": item.status,
        },
    )
    db.commit()
    db.refresh(item)
    return _to_followup_out(item)


@router.delete("/{followup_id}", response_model=FollowUpOut)
def cancel_followup(
    followup_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = (
        db.query(FollowUp)
        .options(joinedload(FollowUp.case_ref), joinedload(FollowUp.creator))
        .filter(FollowUp.id == followup_id)
        .first()
    )
    if not item or not item.case_ref:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Follow-up not found.")
    _assert_staff_case_access(item.case_ref, current_user)

    if item.status in {"completed", "cancelled"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel a follow-up that is already '{item.status}'.",
        )

    previous_status = item.status
    item.status = "cancelled"
    record_audit_event(
        db,
        actor_id=current_user.id,
        action="followup.cancelled",
        target_type="followup",
        target_id=item.id,
        details={
            "case_id": item.case_id,
            "previous_status": previous_status,
            "new_status": "cancelled",
        },
    )
    db.commit()
    db.refresh(item)
    return _to_followup_out(item)
