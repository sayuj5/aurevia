import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    action: Mapped[str] = mapped_column(String, index=True, nullable=False)
    target_type: Mapped[str] = mapped_column(String, index=True, nullable=False)
    target_id: Mapped[str | None] = mapped_column(String, index=True, nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        index=True,
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    actor = relationship("User", foreign_keys=[actor_id])
