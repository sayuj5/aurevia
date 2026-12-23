from datetime import datetime, timezone
import secrets
import string

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_role
from app.core.security import hash_password
from app.db.database import get_db
from app.models.audit import AuditLog
from app.models.case import Alert, Case, FollowUp
from app.models.user import User
from app.schemas.admin import (
    AdminOverviewOut,
    AuditLogOut,
    AuditLogPage,
    StaffCreateRequest,
    StaffCreateResponse,
    StaffPage,
    StaffStatusUpdateRequest,
    StaffUpdateRequest,
)
from app.schemas.user import UserOut
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/admin", tags=["admin"])

_MANAGEABLE_STAFF_ROLES = ("counselor", "doctor", "police")


def _generate_temporary_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%^&*"),
    ]
    rest = [secrets.choice(alphabet) for _ in range(max(length - len(required), 8))]
    chars = required + rest
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


@router.get("/overview", response_model=AdminOverviewOut)
def get_admin_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    now = datetime.now(timezone.utc)
    total_users = db.query(User).count()
    active_staff = (
        db.query(User)
        .filter(User.role.in_(_MANAGEABLE_STAFF_ROLES), User.is_active.is_(True))
        .count()
    )
    inactive_staff = (
        db.query(User)
        .filter(User.role.in_(_MANAGEABLE_STAFF_ROLES), User.is_active.is_(False))
        .count()
    )
    total_cases = db.query(Case).count()
    unassigned_cases = db.query(Case).filter(Case.assigned_to.is_(None)).count()
    cases_assigned_to_inactive_staff = (
        db.query(Case)
        .join(User, Case.assigned_to == User.id)
        .filter(User.is_active.is_(False))
        .count()
    )
    new_alerts = db.query(Alert).filter(Alert.status == "new").count()
    acknowledged_alerts = db.query(Alert).filter(Alert.status == "acknowledged").count()
    overdue_followups = (
        db.query(FollowUp)
        .filter(FollowUp.status == "scheduled", FollowUp.scheduled_for < now)
        .count()
    )

    return AdminOverviewOut(
        total_users=total_users,
        active_staff=active_staff,
        inactive_staff=inactive_staff,
        total_cases=total_cases,
        unassigned_cases=unassigned_cases,
        cases_assigned_to_inactive_staff=cases_assigned_to_inactive_staff,
        new_alerts=new_alerts,
        acknowledged_alerts=acknowledged_alerts,
        overdue_followups=overdue_followups,
    )


@router.get("/staff", response_model=StaffPage)
def list_staff_directory(
    role: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    query = db.query(User).filter(User.role.in_(_MANAGEABLE_STAFF_ROLES))
    if role:
        if role not in _MANAGEABLE_STAFF_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid staff role filter.",
            )
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(User.email.ilike(term), User.display_name.ilike(term)))

    total = query.count()
    rows = query.order_by(User.created_at.desc()).offset(offset).limit(limit).all()
    return StaffPage(items=rows, total=total, limit=limit, offset=offset)


@router.get("/staff/{user_id}", response_model=UserOut)
def get_staff_detail(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    user = (
        db.query(User)
        .filter(User.id == user_id, User.role.in_(_MANAGEABLE_STAFF_ROLES))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff account not found.")
    return user


@router.post("/staff", response_model=StaffCreateResponse, status_code=status.HTTP_201_CREATED)
def create_staff_account(
    payload: StaffCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    clean_name = payload.display_name.strip()
    if not clean_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Display name cannot be empty.",
        )

    temp_password = _generate_temporary_password()
    user = User(
        email=normalized_email,
        hashed_password=hash_password(temp_password),
        role=payload.role,
        display_name=clean_name,
        is_active=True,
        must_change_password=True,
    )
    db.add(user)
    db.flush()

    record_audit_event(
        db,
        actor_id=current_user.id,
        action="staff.created",
        target_type="user",
        target_id=user.id,
        details={"role": user.role, "is_active": True},
    )
    db.commit()
    db.refresh(user)
    return StaffCreateResponse(user=user, temporary_password=temp_password)


@router.patch("/staff/{user_id}", response_model=UserOut)
def update_staff_profile(
    user_id: str,
    payload: StaffUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    user = (
        db.query(User)
        .filter(User.id == user_id, User.role.in_(_MANAGEABLE_STAFF_ROLES))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff account not found.")

    changes: dict[str, str] = {}
    if payload.display_name is not None:
        clean_name = payload.display_name.strip()
        if not clean_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Display name cannot be empty.",
            )
        user.display_name = clean_name
        changes["display_name_updated"] = "true"

    if payload.role is not None and payload.role != user.role:
        changes["previous_role"] = user.role
        changes["new_role"] = payload.role
        user.role = payload.role

    if changes:
        record_audit_event(
            db,
            actor_id=current_user.id,
            action="staff.updated",
            target_type="user",
            target_id=user.id,
            details=changes,
        )
    db.commit()
    db.refresh(user)
    return user


@router.patch("/staff/{user_id}/status", response_model=UserOut)
def update_staff_status(
    user_id: str,
    payload: StaffStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    if user_id == current_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    if user.role == "admin":
        if not payload.is_active:
            active_admins = (
                db.query(User)
                .filter(User.role == "admin", User.is_active.is_(True))
                .with_for_update()
                .all()
            )
            if len(active_admins) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot deactivate the last active administrator.",
                )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrator accounts cannot be modified through the staff-status endpoint.",
        )

    if user.role not in _MANAGEABLE_STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only counselor, doctor, and police accounts can be managed here.",
        )

    previous_active = user.is_active
    user.is_active = payload.is_active
    if previous_active != payload.is_active:
        record_audit_event(
            db,
            actor_id=current_user.id,
            action="staff.activated" if payload.is_active else "staff.deactivated",
            target_type="user",
            target_id=user.id,
            details={
                "role": user.role,
                "previous_is_active": previous_active,
                "new_is_active": payload.is_active,
            },
        )
    db.commit()
    db.refresh(user)
    return user


@router.get("/audit-logs", response_model=AuditLogPage)
def list_audit_logs(
    action: str | None = Query(default=None),
    actor_id: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if actor_id:
        query = query.filter(AuditLog.actor_id == actor_id)
    if target_type:
        query = query.filter(AuditLog.target_type == target_type)
    if date_from:
        query = query.filter(AuditLog.created_at >= date_from)
    if date_to:
        query = query.filter(AuditLog.created_at <= date_to)

    total = query.count()
    rows = (
        query.options(joinedload(AuditLog.actor))
        .order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = [
        AuditLogOut(
            id=row.id,
            actor_id=row.actor_id,
            actor_email=row.actor.email if row.actor else None,
            actor_name=row.actor.display_name if row.actor else None,
            action=row.action,
            target_type=row.target_type,
            target_id=row.target_id,
            details=row.details or {},
            created_at=row.created_at,
        )
        for row in rows
    ]
    return AuditLogPage(items=items, total=total, limit=limit, offset=offset)
