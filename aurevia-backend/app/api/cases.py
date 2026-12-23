from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.case import Assessment, Case, RiskAssessment
from app.models.user import User
from app.schemas.case import (
    AssessmentHistoryItem,
    AssessmentHistoryPage,
    AssessmentResponsesOut,
    CaseResponse,
    CaseUpdate,
    FeatureAttribution,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/cases", tags=["cases"])

_STAFF_ROLES = {"counselor", "doctor", "police"}


def _build_case_response(c: Case, db: Session) -> CaseResponse:
    latest_risk = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.case_id == c.id)
        .order_by(RiskAssessment.created_at.desc())
        .first()
    )
    latest_assessment = (
        db.query(Assessment)
        .filter(Assessment.case_id == c.id)
        .order_by(Assessment.created_at.desc())
        .first()
    )
    assessment_count = db.query(Assessment).filter(Assessment.case_id == c.id).count()
    score = latest_risk.score if latest_risk else 0
    tier = latest_risk.tier if latest_risk else "low"
    is_crisis = latest_risk.is_crisis if latest_risk else False
    attribution = latest_risk.attribution if latest_risk else []
    assigned_to_name = (
        (c.assignee.display_name or c.assignee.email)
        if c.assignee
        else None
    )

    return CaseResponse(
        id=c.id,
        assessment_id=latest_assessment.id if latest_assessment else None,
        code=c.code,
        score=score,
        tier=tier,
        is_crisis=is_crisis,
        status=c.status,
        district=c.district or "Unknown",
        language=latest_assessment.language if latest_assessment else "en",
        assigned_to=c.assigned_to,
        assigned_to_name=assigned_to_name,
        assigned_to_active=c.assignee.is_active if c.assignee else None,
        assessment_count=assessment_count,
        created_at=c.created_at,
        updated_at=c.updated_at,
        scoring_note=latest_risk.summary if latest_risk else None,
        featureAttribution=[FeatureAttribution(**attr) for attr in attribution],
    )


def build_assessment_history_item(
    assessment: Assessment,
    case_obj: Case,
    risk: RiskAssessment | None,
) -> AssessmentHistoryItem:
    raw = assessment.responses if isinstance(assessment.responses, dict) else {}
    raw_answers = raw.get("answers", [])
    answers = [str(a) for a in raw_answers] if isinstance(raw_answers, list) else []
    note = str(raw.get("note", "") or "")

    return AssessmentHistoryItem(
        id=assessment.id,
        case_id=case_obj.id,
        case_code=case_obj.code,
        case_status=case_obj.status,
        language=assessment.language,
        responses=AssessmentResponsesOut(answers=answers, note=note),
        score=risk.score if risk else 0,
        tier=risk.tier if risk else "low",
        is_crisis=risk.is_crisis if risk else False,
        scoring_note=risk.summary if risk else None,
        created_at=assessment.created_at,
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
        previous_assignee = c.assigned_to
        if payload.assigned_to == "":
            c.assigned_to = None
            if previous_assignee is not None:
                record_audit_event(
                    db,
                    actor_id=current_user.id,
                    action="case.unassigned",
                    target_type="case",
                    target_id=c.id,
                    details={"previous_assigned_to": previous_assignee, "new_assigned_to": None},
                )
        else:
            assignee = db.query(User).filter(User.id == payload.assigned_to).first()
            if not assignee or assignee.role not in _STAFF_ROLES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assignee must be a counselor, doctor, or police user.",
                )
            if not assignee.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot assign case to an inactive staff account.",
                )
            c.assigned_to = payload.assigned_to
            action_name = "case.reassigned" if previous_assignee else "case.assigned"
            record_audit_event(
                db,
                actor_id=current_user.id,
                action=action_name,
                target_type="case",
                target_id=c.id,
                details={
                    "previous_assigned_to": previous_assignee,
                    "new_assigned_to": payload.assigned_to,
                    "assignee_role": assignee.role,
                },
            )

    if payload.status is not None:
        if current_user.role != "admin" and not (
            current_user.role in _STAFF_ROLES and c.assigned_to == current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators or the assigned professional can update case status.",
            )
        previous_status = c.status
        c.status = payload.status
        if previous_status != payload.status:
            record_audit_event(
                db,
                actor_id=current_user.id,
                action="case.status_updated",
                target_type="case",
                target_id=c.id,
                details={"previous_status": previous_status, "new_status": payload.status},
            )

    db.commit()
    db.refresh(c)
    return _build_case_response(c, db)


@router.get("/{case_id}/assessments", response_model=AssessmentHistoryPage)
def get_case_assessments(
    case_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    c = db.query(Case).filter(Case.id == case_id).first()
    if not c:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    _assert_case_access(c, current_user)

    base_query = db.query(Assessment).filter(Assessment.case_id == c.id)
    total = base_query.count()
    rows = (
        base_query.order_by(Assessment.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    assessment_ids = [row.id for row in rows]
    risk_by_assessment: dict[str, RiskAssessment] = {}
    if assessment_ids:
        risks = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.assessment_id.in_(assessment_ids))
            .all()
        )
        risk_by_assessment = {r.assessment_id: r for r in risks if r.assessment_id}

    items = [
        build_assessment_history_item(row, c, risk_by_assessment.get(row.id))
        for row in rows
    ]
    return AssessmentHistoryPage(items=items, total=total, limit=limit, offset=offset)
