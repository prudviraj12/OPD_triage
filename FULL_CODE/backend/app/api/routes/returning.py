"""Returning patient smart registration: identity verification, then a history summary for autofill."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import StringConstraints, model_validator
from sqlalchemy import select

from backend.app.models import Department, Intake, Visit, utc_stamp
from backend.app.schemas import InputModel, past_date
from backend.app.services.patients import identity
from backend.app.services.patients.visits import audit, find_patient
from backend.app.api.dependencies import Db, Nurse

router = APIRouter(prefix="/api/patients", tags=["Returning patients"])


class VerifyInput(InputModel):
    date_of_birth: date | None = None
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    method: Literal["verbal", "id_card", "family", "staff_known"]


class Verified(InputModel):
    verification: Annotated[str, StringConstraints(min_length=1, max_length=400)]


class DemographicsInput(Verified):
    date_of_birth: date

    @model_validator(mode="after")
    def check(self):
        past_date(self.date_of_birth)
        return self


def age_on(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))


@router.post("/{code}/verify")
def verify(code: str, data: VerifyInput, request: Request, db: Db, nurse: Nurse):
    patient = find_patient(db, code)
    try:
        result = identity.verify(request.app.state.settings.secret, patient, nurse.id, data.date_of_birth, data.name)
    except HTTPException:
        audit(db, nurse.id, "identity_verification_failed", None, patient=patient.code)
        db.commit()
        raise
    audit(db, nurse.id, "identity_verified", None, patient=patient.code, method=data.method, basis=result["basis"])
    db.commit()
    return {**result, "method": data.method}


@router.post("/{code}/summary")
def summary(code: str, data: Verified, request: Request, db: Db, nurse: Nurse):
    """Historical information for a verified patient. Previous vital signs, symptoms and triage
    priorities are deliberately excluded: they must never be reused for a new visit."""
    identity.require(request.app.state.settings.secret, data.verification, code, nurse.id)
    patient = find_patient(db, code)
    rows = db.execute(
        select(Visit, Intake, Department.name)
        .join(Intake, (Intake.visit_id == Visit.id) & (Intake.revision == Visit.revision))
        .outerjoin(Department, Department.id == Visit.department_id)
        .where(Visit.patient_id == patient.id).order_by(Visit.arrival.desc())
    ).all()
    history: dict[str, list] = {key: [] for key in ("conditions", "medications", "allergies", "history")}
    for visit, intake, _ in rows:
        for key in history:
            value = (getattr(intake, key) or "").strip()
            if value and value not in {item["value"] for item in history[key]}:
                history[key].append({"value": value, "recorded_at": utc_stamp(visit.arrival), "visit_id": visit.id})
    latest = rows[0][1] if rows else None
    demographics = {
        "name": patient.name,
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "age": age_on(patient.date_of_birth, date.today()) if patient.date_of_birth else None,
        "age_basis": "date_of_birth" if patient.date_of_birth else None,
        "gender": latest.gender if latest else None,
        "gender_recorded_at": utc_stamp(rows[0][0].arrival) if rows else None,
    }
    audit(db, nurse.id, "patient_history_summary_viewed", None, patient=patient.code)
    db.commit()
    return {
        "code": patient.code, "demographics": demographics, "history": history,
        "visits": [{"id": visit.id, "arrival": utc_stamp(visit.arrival), "status": visit.status,
                    "department": department} for visit, _, department in rows],
        "excluded": ["vital signs", "symptoms", "triage priorities"],
    }


@router.patch("/{code}/demographics")
def update_demographics(code: str, data: DemographicsInput, request: Request, db: Db, nurse: Nurse):
    identity.require(request.app.state.settings.secret, data.verification, code, nurse.id)
    patient = find_patient(db, code)
    changed = patient.date_of_birth != data.date_of_birth
    patient.date_of_birth = data.date_of_birth
    audit(db, nurse.id, "patient_demographics_updated", None, patient=patient.code, field="date_of_birth", changed=changed)
    db.commit()
    return {"code": patient.code, "has_date_of_birth": True}
