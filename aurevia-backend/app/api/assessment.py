import asyncio
import logging
import random

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.database import get_db
from app.models.case import Alert, Assessment, Case, RiskAssessment
from app.models.user import User
from app.schemas.case import AssessmentSubmit, CaseResponse, FeatureAttribution
from app.services.ai_service import _contains_crisis_language
from app.services.scoring_engine import calculate_risk_score

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/assessment", tags=["assessment"])


async def _score_text_distress(text: str) -> tuple[float, str, bool, str | None]:
    """
    Score text distress signal.
    Returns (nlp_score, analysis_mode, ai_available, scoring_note).
    Never represents rule-based/heuristic fallback as ML inference.
    """
    if settings.ai_service_url:
        endpoint = f"{settings.ai_service_url.rstrip('/')}/api/v1/nlp/analyze"
        headers = {}
        if settings.ai_service_api_key:
            headers["X-API-Key"] = settings.ai_service_api_key
        try:
            async with httpx.AsyncClient(timeout=settings.ai_request_timeout_seconds) as client:
                resp = await client.post(endpoint, json={"text": text}, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                model_info = data.get("model") or {}
                indicators = model_info.get("indicators") or {}
                model_mode = str(model_info.get("mode", "production")).lower()
                label = str(indicators.get("sentiment_label", "")).upper()
                score = float(indicators.get("sentiment_score", 0.5))

                if _contains_crisis_language(text):
                    nlp_score = max(0.85, score if label == "NEGATIVE" else 0.85)
                elif label == "NEGATIVE":
                    nlp_score = min(1.0, max(0.4, score * 0.85))
                elif label == "POSITIVE":
                    nlp_score = max(0.1, 1.0 - score)
                else:
                    nlp_score = 0.4

                analysis_mode = "demo" if model_mode == "demo" else "ml_inference"
                note = "Demo AI mode active; not real ML inference." if model_mode == "demo" else None
                return nlp_score, analysis_mode, True, note
        except Exception as exc:
            logger.error("AI service call failed (%s)", type(exc).__name__)
            if settings.is_production or settings.ai_inference_required:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="ML inference is required but the AI inference service is unavailable.",
                ) from exc
    elif settings.ai_inference_required:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML inference is required but AI_SERVICE_URL is not configured.",
        )

    rule_note = "Rule-based keyword and heuristic triage only; ML inference was not used."
    if _contains_crisis_language(text):
        return 0.9, "rule_based", False, rule_note
    if len(text) > 50:
        return 0.55, "rule_based", False, rule_note
    return 0.3, "rule_based", False, rule_note


@router.post("", response_model=CaseResponse)
async def submit_assessment(
    payload: AssessmentSubmit,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    actual_user_id = current_user.id
    combined_text = " ".join(payload.responses) + " " + payload.incident_note

    # 1. Analyze text for distress
    nlp_score, analysis_mode, ai_available, scoring_note = await _score_text_distress(combined_text)

    # 2. Score Risk
    risk_result = calculate_risk_score(
        nlp_score=nlp_score,
        vocal_score=None,
        case_history_score=0.2,
        follow_up_score=0.1,
        text_content=combined_text,
    )

    # 3. DB Persistence — strictly bound to current_user
    active_case = (
        db.query(Case)
        .filter(Case.user_id == actual_user_id, Case.status == "open")
        .first()
    )
    if not active_case:
        code_str = f"AV-{random.randint(1000, 9999)}"
        active_case = Case(user_id=actual_user_id, code=code_str, district="Unassigned")
        db.add(active_case)
        db.flush()

    assessment = Assessment(
        case_id=active_case.id,
        language=payload.language,
        responses={"answers": payload.responses, "note": payload.incident_note},
    )
    db.add(assessment)
    db.flush()

    risk_assessment = RiskAssessment(
        case_id=active_case.id,
        assessment_id=assessment.id,
        score=risk_result["score"],
        tier=risk_result["tier"],
        is_crisis=risk_result["is_crisis"],
        attribution=risk_result["attribution"],
        summary=scoring_note,
    )
    db.add(risk_assessment)

    if risk_result["tier"] in ["high", "critical"]:
        existing_alert = (
            db.query(Alert)
            .filter(Alert.assessment_id == assessment.id)
            .first()
        )
        if not existing_alert:
            alert = Alert(
                case_id=active_case.id,
                assessment_id=assessment.id,
                tier=risk_result["tier"],
                status="new",
                message=f"Urgent review required: {risk_result['tier'].upper()} risk detected.",
                is_read=False,
            )
            db.add(alert)

    db.commit()

    from app.api.websocket import _on_background_task_done, manager
    task = asyncio.create_task(
        manager.broadcast_to_redis(
            {
                "type": "RISK_ESCALATION",
                "payload": {
                    "caseId": active_case.id,
                    "score": risk_result["score"],
                    "tier": risk_result["tier"],
                },
            }
        )
    )
    task.add_done_callback(_on_background_task_done)

    return CaseResponse(
        id=active_case.id,
        assessment_id=assessment.id,
        code=active_case.code,
        score=risk_result["score"],
        tier=risk_result["tier"],
        is_crisis=risk_result["is_crisis"],
        status=active_case.status,
        district=active_case.district,
        language=payload.language,
        assigned_to=active_case.assigned_to,
        analysis_mode=analysis_mode,
        ai_available=ai_available,
        scoring_note=scoring_note,
        featureAttribution=[FeatureAttribution(**attr) for attr in risk_result["attribution"]],
    )
