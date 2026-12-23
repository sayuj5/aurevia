from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db.database import get_db
from app.models.user import User
from app.schemas.user import UserOut
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/users", tags=["users"])


class UserRoleUpdate(BaseModel):
    role: Literal["citizen", "counselor", "doctor", "police", "admin"]


@router.get("/me", response_model=UserOut)
def read_current_user(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.get("/staff", response_model=list[UserOut])
def list_staff_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    return (
        db.query(User)
        .filter(
            User.role.in_(["counselor", "doctor", "police"]),
            User.is_active.is_(True),
        )
        .order_by(User.created_at.asc())
        .all()
    )


@router.patch("/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: str,
    payload: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.role == "admin" and payload.role != "admin":
        active_admins = (
            db.query(User)
            .filter(User.role == "admin", User.is_active.is_(True))
            .with_for_update()
            .all()
        )
        if len(active_admins) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the last active administrator.",
            )
    previous_role = user.role
    user.role = payload.role
    if previous_role != payload.role:
        record_audit_event(
            db,
            actor_id=current_user.id,
            action="user.role_updated",
            target_type="user",
            target_id=user.id,
            details={"previous_role": previous_role, "new_role": payload.role},
        )
    db.commit()
    db.refresh(user)
    return user


@router.get("/admin-check")
def admin_only_check(current_user: User = Depends(require_role("admin"))):
    return {"message": f"Welcome, admin {current_user.email}"}
