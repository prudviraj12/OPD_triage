"""AI assessment revisions and the nurse decisions that confirm or override them."""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database.base import Base
from .timestamps import utcnow


class Assessment(Base):
    __tablename__ = "assessments"
    __table_args__ = (
        CheckConstraint("priority BETWEEN 1 AND 5", name="ck_assessment_priority"),
        Index("ix_assessment_visit_intake", "visit_id", "intake_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id"), index=True)
    intake_id: Mapped[int] = mapped_column(ForeignKey("intakes.id"))
    status: Mapped[str] = mapped_column(String(20))
    priority: Mapped[int | None]
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    source: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class NurseDecision(Base):
    __tablename__ = "nurse_decisions"
    __table_args__ = (CheckConstraint("priority BETWEEN 1 AND 5", name="ck_decision_priority"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id"), index=True)
    intake_id: Mapped[int] = mapped_column(ForeignKey("intakes.id"))
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessments.id"))
    nurse_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(16))
    priority: Mapped[int]
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
