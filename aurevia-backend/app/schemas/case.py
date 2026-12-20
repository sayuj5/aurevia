from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class AssessmentSubmit(BaseModel):
    responses: list[str] = Field(..., description="List of responses to the assessment questions")
    incident_note: str = Field("", description="Optional urgent note")
    language: str = "en"


class FeatureAttribution(BaseModel):
    feature: str
    contribution: float


class CaseResponse(BaseModel):
    id: str
    code: str
    score: int
    tier: str
    is_crisis: bool
    status: str
    district: str | None
    language: str
    assigned_to: str | None = None
    analysis_mode: str = "rule_based"
    ai_available: bool = False
    scoring_note: str | None = None
    featureAttribution: list[FeatureAttribution]
    
    class Config:
        from_attributes = True


class CaseUpdate(BaseModel):
    status: Literal["open", "in_review", "closed"] | None = None
    assigned_to: str | None = None

class AlertResponse(BaseModel):
    id: str
    message: str
    is_read: bool
    created_at: datetime
    
    class Config:
        from_attributes = True
