import uuid
from datetime import datetime, timezone

from sqlalchemy import String, DateTime, Float, Boolean, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False) # e.g. AV-1234
    district: Mapped[str] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, default="open") # open, in_review, closed
    assigned_to: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("User", foreign_keys=[user_id])
    assignee = relationship("User", foreign_keys=[assigned_to])
    assessments = relationship("Assessment", back_populates="case_ref", cascade="all, delete-orphan")
    risk_assessments = relationship("RiskAssessment", back_populates="case_ref", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="case_ref", cascade="all, delete-orphan")
    follow_ups = relationship("FollowUp", back_populates="case_ref", cascade="all, delete-orphan")


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    language: Mapped[str] = mapped_column(String, default="en")
    responses: Mapped[dict] = mapped_column(JSON, default=dict)
    audio_path: Mapped[str] = mapped_column(String, nullable=True) # if voice was used
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    case_ref = relationship("Case", back_populates="assessments")
    risk_assessment = relationship("RiskAssessment", back_populates="assessment", uselist=False, cascade="all, delete-orphan")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id"), unique=True, nullable=True)
    
    score: Mapped[int] = mapped_column(default=0)
    tier: Mapped[str] = mapped_column(String, default="low") # low, moderate, high, critical
    is_crisis: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution: Mapped[list] = mapped_column(JSON, default=list) # SHAP / illustrative feature contribution
    summary: Mapped[str] = mapped_column(String, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    case_ref = relationship("Case", back_populates="risk_assessments")
    assessment = relationship("Assessment", back_populates="risk_assessment")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    message: Mapped[str] = mapped_column(String, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    case_ref = relationship("Case", back_populates="alerts")


class FollowUp(Base):
    __tablename__ = "follow_ups"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True, nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String, default="pending") # pending, completed, missed, disengaged
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    case_ref = relationship("Case", back_populates="follow_ups")
