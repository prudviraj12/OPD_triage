"""Patients, including unidentified emergency arrivals and merged records."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database.base import Base
from .timestamps import utcnow


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    # registered | unidentified (emergency arrival without identity) | merged
    identity_status: Mapped[str] = mapped_column(String(20), default="registered", server_default="registered")
    merged_into_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"))
