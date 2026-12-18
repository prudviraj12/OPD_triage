"""Provenance of AI-assisted intake fields and readings from medical devices."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database.base import Base
from .timestamps import utcnow


class IntakeFieldSource(Base):
    """Provenance of each intake field: where the value came from and how a nurse verified it.
    Raw transcripts and document text are deliberately not stored."""
    __tablename__ = "intake_field_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    intake_id: Mapped[int] = mapped_column(ForeignKey("intakes.id"), index=True)
    field: Mapped[str] = mapped_column(String(40))
    source: Mapped[str] = mapped_column(String(20))  # manual | voice | ocr | history | device | question
    status: Mapped[str] = mapped_column(String(20))  # accepted | edited | entered
    confidence: Mapped[float | None] = mapped_column(Float)
    verified_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class DeviceReading(Base):
    __tablename__ = "device_readings"
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    device_type: Mapped[str] = mapped_column(String(30))
    kind: Mapped[str] = mapped_column(String(20))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(12))
    raw_value: Mapped[float] = mapped_column(Float)
    raw_unit: Mapped[str] = mapped_column(String(12))
    measured_at: Mapped[datetime] = mapped_column(DateTime)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending | confirmed | rejected
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
