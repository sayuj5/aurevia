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
    assessment_id: str | None = None
    code: str
    score: int
    tier: str
    is_crisis: bool
    status: str
    district: str | None
    language: str
    assigned_to: str | None = None
    assigned_to_name: str | None = None
    assigned_to_active: bool | None = None
    assessment_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None
    analysis_mode: str = "rule_based"
    ai_available: bool = False
    scoring_note: str | None = None
    featureAttribution: list[FeatureAttribution]
    
    class Config:
        from_attributes = True


class AssessmentResponsesOut(BaseModel):
    answers: list[str] = Field(default_factory=list)
    note: str = ""


class AssessmentHistoryItem(BaseModel):
    id: str
    case_id: str
    case_code: str
    case_status: str
    language: str
    responses: AssessmentResponsesOut
    score: int
    tier: str
    is_crisis: bool
    scoring_note: str | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class AssessmentHistoryPage(BaseModel):
    items: list[AssessmentHistoryItem]
    total: int
    limit: int
    offset: int


class CaseUpdate(BaseModel):
    status: Literal["open", "in_review", "closed"] | None = None
    assigned_to: str | None = None

class AlertResponse(BaseModel):
    id: str
    case_id: str
    case_code: str | None = None
    assessment_id: str | None = None
    tier: str = "high"
    status: str = "new"
    message: str
    is_read: bool
    acknowledged_by: str | None = None
    acknowledged_at: datetime | None = None
    resolved_by: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    
    class Config:
        from_attributes = True


class AlertPage(BaseModel):
    items: list[AlertResponse]
    total: int
    limit: int
    offset: int


class AlertUpdate(BaseModel):
    status: Literal["acknowledged", "resolved"]


class FollowUpCreate(BaseModel):
    case_id: str
    scheduled_for: datetime
    notes: str | None = Field(default=None, max_length=1000)


class FollowUpUpdate(BaseModel):
    status: Literal["scheduled", "completed", "cancelled", "missed"] | None = None
    scheduled_for: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class FollowUpOut(BaseModel):
    id: str
    case_id: str
    case_code: str | None = None
    created_by: str | None = None
    created_by_name: str | None = None
    scheduled_for: datetime
    status: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime | None = None

    class Config:
        from_attributes = True


class FollowUpPage(BaseModel):
    items: list[FollowUpOut]
    total: int
    limit: int
    offset: int


class ClinicalNoteCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


class ClinicalNoteUpdate(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


class ClinicalNoteOut(BaseModel):
    id: str
    case_id: str
    author_id: str
    author_name: str | None = None
    author_role: str | None = None
    content: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ClinicalNotePage(BaseModel):
    items: list[ClinicalNoteOut]
    total: int
    limit: int
    offset: int
