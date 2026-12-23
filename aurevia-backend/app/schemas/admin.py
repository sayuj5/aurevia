from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserOut

StaffRoleLiteral = Literal["counselor", "doctor", "police"]


class AdminOverviewOut(BaseModel):
    total_users: int
    active_staff: int
    inactive_staff: int
    total_cases: int
    unassigned_cases: int
    cases_assigned_to_inactive_staff: int
    new_alerts: int
    acknowledged_alerts: int
    overdue_followups: int


class StaffCreateRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=80)
    email: EmailStr
    role: StaffRoleLiteral


class StaffCreateResponse(BaseModel):
    user: UserOut
    temporary_password: str


class StaffUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    role: StaffRoleLiteral | None = None


class StaffStatusUpdateRequest(BaseModel):
    is_active: bool


class StaffPage(BaseModel):
    items: list[UserOut]
    total: int
    limit: int
    offset: int


class AuditLogOut(BaseModel):
    id: str
    actor_id: str | None
    actor_email: str | None = None
    actor_name: str | None = None
    action: str
    target_type: str
    target_id: str | None = None
    details: dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogPage(BaseModel):
    items: list[AuditLogOut]
    total: int
    limit: int
    offset: int
