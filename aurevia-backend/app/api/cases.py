from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.case import Case, RiskAssessment
from app.models.user import User
from app.schemas.case import CaseResponse, CaseUpdate, FeatureAttribution

router = APIRouter(prefix="/cases", tags=["cases"])

_STAFF_ROLES = {"counselor", "doctor", "police"}


def _build_case_response(c: Case, db: Session) -> CaseResponse:
    latest_risk = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.case_id == c.id)
        .order_by(RiskAssessment.created_at.desc())
        .first()
    )
    score = latest_risk.score if latest_risk else 0
    tier = latest_risk.tier if latest_risk else "low"
    is_crisis = latest_risk.is_crisis if latest_risk else False
    attribution = latest_risk.attribution if latest_risk else []

    return CaseResponse(
        id=c.id,
        code=c.code,
        score=score,
        tier=tier,
        is_crisis=is_crisis,
        status=c.status,
        district=c.district or "Unknown",
        language="en",
        assigned_to=c.assigned_to,
        featureAttribution=[FeatureAttribution(**attr) for attr in attribution],
    )


def _assert_case_access(c: Case, current_user: User) -> None:
    if current_user.role == "admin":
        return
    if current_user.role == "citizen" and c.user_id == current_user.id:
        return
    if current_user.role in _STAFF_ROLES and c.assigned_to == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this case.",
    )


@router.get("", response_model=list[CaseResponse])
def get_cases(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Case)
    if current_user.role == "admin":
        cases = query.all()
    elif current_user.role in _STAFF_ROLES:
        cases = query.filter(Case.assigned_to == current_user.id).all()
    else:
        cases = query.filter(Case.user_id == current_user.id).all()

    return [_build_case_response(c, db) for c in cases]


@router.get("/{case_id}", response_model=CaseResponse)
def get_case_detail(
    case_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    _assert_case_access(c, current_user)
    return _build_case_response(c, db)


@router.patch("/{case_id}", response_model=CaseResponse)
def update_case(
    case_id: str,
    payload: CaseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

    if payload.assigned_to is not None:
        if current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can assign cases.",
            )
        assignee = db.query(User).filter(User.id == payload.assigned_to).first()
        if not assignee or assignee.role not in (_STAFF_ROLES | {"admin"}):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee must be a verified counselor, doctor, police, or admin user.",
            )
        c.assigned_to = payload.assigned_to

    if payload.status is not None:
        if current_user.role != "admin" and not (
            current_user.role in _STAFF_ROLES and c.assigned_to == current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators or the assigned professional can update case status.",
            )
        c.status = payload.status

    db.commit()
    db.refresh(c)
    return _build_case_response(c, db)
