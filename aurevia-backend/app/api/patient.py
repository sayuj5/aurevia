from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.cases import build_assessment_history_item
from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.case import Assessment, Case
from app.models.user import User
from app.schemas.case import AssessmentHistoryItem, AssessmentHistoryPage

router = APIRouter(prefix="/patient", tags=["patient"])


@router.get("/assessments", response_model=AssessmentHistoryPage)
def list_my_assessments(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    base_query = (
        db.query(Assessment)
        .join(Case, Assessment.case_id == Case.id)
        .filter(Case.user_id == current_user.id)
    )
    total = base_query.count()
    rows = (
        base_query.options(
            joinedload(Assessment.case_ref),
            joinedload(Assessment.risk_assessment),
        )
        .order_by(Assessment.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = [
        build_assessment_history_item(row, row.case_ref, row.risk_assessment)
        for row in rows
    ]
    return AssessmentHistoryPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/assessments/{assessment_id}", response_model=AssessmentHistoryItem)
def get_my_assessment_detail(
    assessment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    row = (
        db.query(Assessment)
        .options(
            joinedload(Assessment.case_ref),
            joinedload(Assessment.risk_assessment),
        )
        .filter(Assessment.id == assessment_id)
        .first()
    )
    if not row or not row.case_ref:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found.",
        )
    if row.case_ref.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this assessment.",
        )
    return build_assessment_history_item(row, row.case_ref, row.risk_assessment)
