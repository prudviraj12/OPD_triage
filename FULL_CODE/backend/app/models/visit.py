"""Visits and their original intake: structured fields, vital signs and the complaint text."""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database.base import Base
from .timestamps import utcnow


class Visit(Base):
    __tablename__ = "visits"
    __table_args__ = (
        CheckConstraint("priority BETWEEN 1 AND 5", name="ck_visit_priority"),
        Index("ix_visit_queue", "status", "priority", "arrived_at"),
        Index("ux_visits_creation_key", "creation_key", unique=True),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    status: Mapped[str] = mapped_column(String(40), default="awaiting_assessment")
    arrival: Mapped[datetime] = mapped_column("arrived_at", DateTime, default=utcnow, index=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    mutation: Mapped[int] = mapped_column(Integer, default=0)
    demo_scenario: Mapped[str | None] = mapped_column(String(40))
    creation_key: Mapped[str | None] = mapped_column(String(36))
    creation_digest: Mapped[str | None] = mapped_column(String(64))
    priority: Mapped[int | None] = mapped_column(Integer)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    consultation_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Intake(Base):
    __tablename__ = "intakes"
    __table_args__ = (UniqueConstraint("visit_id", "revision", name="uq_intake_revision"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id"), index=True)
    revision: Mapped[int]
    age_months: Mapped[int | None] = mapped_column(Integer)
    pregnant: Mapped[str | None] = mapped_column(String(10))
    arrival_mode: Mapped[str | None] = mapped_column(String(30))
    age: Mapped[int]
    gender: Mapped[str] = mapped_column(String(24))
    history: Mapped[str] = mapped_column(Text, default="")
    conditions: Mapped[str] = mapped_column(Text, default="")
    medications: Mapped[str] = mapped_column(Text, default="")
    allergies: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class VitalSigns(Base):
    __tablename__ = "vital_signs"
    id: Mapped[int] = mapped_column(primary_key=True)
    intake_id: Mapped[int] = mapped_column(ForeignKey("intakes.id"), unique=True)
    systolic: Mapped[float | None] = mapped_column(Float)
    diastolic: Mapped[float | None] = mapped_column(Float)
    heart_rate: Mapped[float | None] = mapped_column(Float)
    respiratory_rate: Mapped[float | None] = mapped_column(Float)
    temperature: Mapped[float | None] = mapped_column(Float)
    spo2: Mapped[float | None] = mapped_column(Float)
    unavailable: Mapped[list] = mapped_column(JSON, default=list)


class Complaint(Base):
    __tablename__ = "complaints"
    id: Mapped[int] = mapped_column(primary_key=True)
    intake_id: Mapped[int] = mapped_column(ForeignKey("intakes.id"), unique=True)
    original: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(12))
    duration_hours: Mapped[float | None] = mapped_column(Float)
    severity: Mapped[int | None]
