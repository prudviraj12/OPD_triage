from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.app.models import Assessment, AuditLog, Complaint, Department, EmergencyAlert, Intake, IntakeFieldSource, NurseDecision, Patient, User, Visit, VitalSigns, utc_stamp
from backend.app.schemas import IntakeInput, VITAL_LABELS
from backend.app.services.assessments.assessment import assess


def audit(db: Session, actor: int | None, action: str, visit_id: int | None = None, **details):
    db.add(AuditLog(visit_id=visit_id, actor_id=actor, action=action, details=details))


def record_sources(db: Session, intake_id: int, provenance, actor: int) -> None:
    """Store per-field provenance (source + verification) without any raw values or text."""
    for item in provenance or ():
        db.add(IntakeFieldSource(intake_id=intake_id, field=item.field, source=item.source,
                                 status=item.status, confidence=item.confidence, verified_by=actor))
    if provenance:
        audit(db, actor, "intake_sources_recorded", None, intake_id=intake_id,
              sources=sorted({item.source for item in provenance}), fields=len(provenance))


def find_visit(db: Session, visit_id: int) -> Visit:
    visit = db.get(Visit, visit_id)
    if visit is None:
        raise HTTPException(404, "Visit not found.")
    return visit


def lock_visit(db: Session, visit_id: int) -> Visit:
    # Acquires a transactional row lock in PostgreSQL and a write lock in SQLite.
    result = db.execute(
        update(Visit).where(Visit.id == visit_id).values(mutation=Visit.mutation + 1)
        .execution_options(synchronize_session=False)
    )
    if not result.rowcount:
        raise HTTPException(404, "Visit not found.")
    db.expire_all()
    return find_visit(db, visit_id)


def match_revision(visit: Visit, revision: int):
    if visit.revision != revision:
        raise HTTPException(409, "The intake was updated. Refresh the visit and review the newest information.")


def find_patient(db: Session, code: str) -> Patient:
    patient = db.scalar(select(Patient).where(Patient.code == code.upper()))
    if patient is None:
        raise HTTPException(404, "Patient not found.")
    return patient


def ensure_department(db: Session, name: str) -> Department:
    from backend.app.services.assessments.catalog import DEPARTMENTS
    department = db.scalar(select(Department).where(Department.name == name))
    if department is None or name not in DEPARTMENTS:
        raise HTTPException(422, "Select a registered department.")
    return department


def register_patient(db: Session, name: str, date_of_birth=None) -> Patient:
    patient = Patient(name=name, code=f"OPD-{uuid4().hex[:10].upper()}", date_of_birth=date_of_birth)
    db.add(patient)
    db.flush()
    return patient


def current_intake(db: Session, visit: Visit) -> Intake:
    return db.scalars(select(Intake).where(Intake.visit_id == visit.id, Intake.revision == visit.revision)).one()


def intake_data(db: Session, intake: Intake) -> dict:
    complaint = db.scalars(select(Complaint).where(Complaint.intake_id == intake.id)).one()
    vitals = db.scalars(select(VitalSigns).where(VitalSigns.intake_id == intake.id)).one()
    return {
        "age_months": intake.age_months, "pregnant": intake.pregnant, "arrival_mode": intake.arrival_mode,
        "age": intake.age, "gender": intake.gender, "history": intake.history,
        "conditions": intake.conditions, "medications": intake.medications, "allergies": intake.allergies,
        "complaint": complaint.original, "language": complaint.language,
        "duration_hours": complaint.duration_hours, "severity": complaint.severity,
        "vitals": {**{key: getattr(vitals, key) for key in VITAL_LABELS}, "unavailable": vitals.unavailable},
    }


def newest_assessment(db: Session, intake_id: int) -> Assessment | None:
    return db.scalar(
        select(Assessment).where(Assessment.intake_id == intake_id).order_by(Assessment.id.desc()).limit(1)
    )


def unacknowledged(db: Session, visit_id: int) -> list[EmergencyAlert]:
    return list(db.scalars(
        select(EmergencyAlert).where(EmergencyAlert.visit_id == visit_id, EmergencyAlert.acknowledged_at.is_(None))
        .order_by(EmergencyAlert.id)
    ))


def store_assessment(db: Session, visit: Visit, intake: Intake, actor: int, result: dict) -> Assessment:
    name = result["department"]
    department = db.scalar(select(Department).where(Department.name == name)) if name else None
    if name and department is None:
        result = {
            **result, "status": "abstained", "priority": None, "department": None, "source": "manual_review",
            "reasons": [*result["reasons"], "The suggested department is absent from the local department directory."],
        }
    assessment = Assessment(
        visit_id=visit.id, intake_id=intake.id, created_by=actor,
        status=result["status"], priority=result["priority"], department_id=department.id if department else None,
        source=result["source"], details=result,
    )
    db.add(assessment)
    if visit.priority is None:
        visit.status = {
            "suggested": "awaiting_assessment",
            "abstained": "manual_review_required",
            "emergency": "emergency_assessment_required",
        }[assessment.status]
    db.flush()
    audit(db, actor, "assessment_saved", visit.id, assessment_id=assessment.id, source=assessment.source)
    return assessment


def store_emergency(db: Session, state, visit: Visit, intake: Intake, data: IntakeInput, actor: int, flags: list[dict], confirmed=None):
    if flags:
        previous = db.scalars(select(EmergencyAlert).where(EmergencyAlert.intake_id == intake.id))
        seen = {flag["id"] for alert in previous for flag in alert.flags}
        newly_triggered = [flag for flag in flags if flag["id"] not in seen]
        if newly_triggered:
            alert = EmergencyAlert(visit_id=visit.id, intake_id=intake.id, flags=newly_triggered)
            db.add(alert)
            db.flush()
            audit(db, actor, "emergency_alert_created", visit.id, alert_id=alert.id, rule_version=state.rules.version)
    open_flags = {
        flag["id"]: flag for alert in unacknowledged(db, visit.id) for flag in alert.flags
    }
    open_flags.update({flag["id"]: flag for flag in flags})
    if open_flags:
        result = assess(data, state.rules, state.complaints, state.models, list(open_flags.values()), confirmed, visit.demo_scenario)
        return store_assessment(db, visit, intake, actor, result)
    return None


def add_intake(db: Session, state, visit: Visit, data: IntakeInput, actor: int) -> Intake:
    intake = Intake(visit_id=visit.id, revision=visit.revision, **data.model_dump(include={
        "age_months", "pregnant", "arrival_mode", "age", "gender", "history", "conditions", "medications", "allergies",
    }))
    db.add(intake)
    db.flush()
    db.add(Complaint(
        intake_id=intake.id, original=data.complaint, language=data.language,
        duration_hours=data.duration_hours, severity=data.severity,
    ))
    db.add(VitalSigns(intake_id=intake.id, **data.vitals.model_dump(exclude={"unavailable"}), unavailable=sorted(data.vitals.unavailable)))
    if not store_emergency(db, state, visit, intake, data, actor, state.rules.check(data)):
        from backend.app.services.assessments.safety_rules import official_row
        from ml.safety.abstention import review_reason
        from ml.safety.vital_validation import clean
        row = official_row(data)
        if review_reason(row, clean(row)):
            result = assess(data, state.rules, state.complaints, state.models, [])
            store_assessment(db, visit, intake, actor, result)
    return intake


def create_visit(
    db: Session, state, patient: Patient, data: IntakeInput, actor: int, scenario: str | None = None, arrival=None,
    creation_key: str | None = None, creation_digest: str | None = None,
):
    visit = Visit(patient_id=patient.id, created_by=actor, demo_scenario=scenario,
                  creation_key=creation_key, creation_digest=creation_digest)
    if arrival is not None:
        visit.arrival = arrival
    db.add(visit)
    db.flush()
    audit(db, actor, "visit_registered", visit.id)
    add_intake(db, state, visit, data, actor)
    return visit


def person_data(patient: Patient) -> dict:
    return {"code": patient.code, "name": patient.name, "created_at": utc_stamp(patient.created_at),
            "identity_status": patient.identity_status, "has_date_of_birth": patient.date_of_birth is not None}


def visit_data(visit: Visit, patient: Patient, department: Department | None) -> dict:
    return {
        "id": visit.id, "patient_code": patient.code, "name": patient.name, "identity_status": patient.identity_status,
        "arrival": utc_stamp(visit.arrival), "status": visit.status, "revision": visit.revision,
        "priority": visit.priority, "department": department.name if department else None,
        "consultation_at": utc_stamp(visit.consultation_at), "completed_at": utc_stamp(visit.completed_at),
    }


def assessment_data(assessment: Assessment | None) -> dict | None:
    if assessment is None:
        return None
    return {**assessment.details, "id": assessment.id, "created_at": utc_stamp(assessment.created_at)}


def alert_data(alert: EmergencyAlert, visit: Visit, patient: Patient) -> dict:
    return {
        "id": alert.id, "visit_id": visit.id, "patient_code": patient.code, "name": patient.name,
        "flags": alert.flags, "created_at": utc_stamp(alert.created_at),
        "acknowledged_at": utc_stamp(alert.acknowledged_at),
    }


def decision_history(db: Session, visit_id: int) -> list[dict]:
    rows = db.execute(
        select(NurseDecision, Department.name, User.display_name, Intake.revision)
        .join(Department, Department.id == NurseDecision.department_id)
        .join(User, User.id == NurseDecision.nurse_id)
        .join(Intake, Intake.id == NurseDecision.intake_id)
        .where(NurseDecision.visit_id == visit_id).order_by(NurseDecision.id.desc())
    )
    return [{
        "id": decision.id, "action": decision.action, "revision": revision,
        "priority": decision.priority, "department": department, "nurse": nurse,
        "reason": decision.reason, "assessment_id": decision.assessment_id,
        "created_at": utc_stamp(decision.created_at),
    } for decision, department, nurse, revision in rows]


def visit_detail(db: Session, visit: Visit) -> dict:
    patient = db.get(Patient, visit.patient_id)
    department = db.get(Department, visit.department_id) if visit.department_id else None
    intake = current_intake(db, visit)
    alerts = db.scalars(select(EmergencyAlert).where(EmergencyAlert.visit_id == visit.id).order_by(EmergencyAlert.id.desc()))
    return {
        **visit_data(visit, patient, department), "intake": intake_data(db, intake),
        "assessment": assessment_data(newest_assessment(db, intake.id)),
        "alerts": [alert_data(alert, visit, patient) for alert in alerts],
        "decisions": decision_history(db, visit.id),
    }


def patient_history(db: Session, patient: Patient) -> dict:
    visits = db.scalars(select(Visit).where(Visit.patient_id == patient.id).order_by(Visit.arrival.desc())).all()
    history = []
    for visit in visits:
        detail = visit_detail(db, visit)
        snapshots = db.scalars(select(Intake).where(Intake.visit_id == visit.id).order_by(Intake.revision.desc()))
        detail["reassessments"] = [
            {
                "revision": intake.revision, "created_at": utc_stamp(intake.created_at), "intake": intake_data(db, intake),
                "assessments": [assessment_data(item) for item in db.scalars(
                    select(Assessment).where(Assessment.intake_id == intake.id).order_by(Assessment.id.desc())
                )],
            }
            for intake in snapshots
        ]
        history.append(detail)
    return {**person_data(patient), "visits": history}


def patient_search(db: Session, query: str, limit: int) -> list[dict]:
    statement = (
        select(Patient, func.count(Visit.id), func.max(Visit.arrival)).outerjoin(Visit)
        .group_by(Patient.id).order_by(func.max(Visit.arrival).desc().nulls_last()).limit(limit)
    )
    statement = statement.where(Patient.identity_status != "merged")
    if query:
        statement = statement.where(Patient.name.icontains(query, autoescape=True) | Patient.code.icontains(query, autoescape=True))
    return [
        {**person_data(patient), "visit_count": count, "last_visit": utc_stamp(last_visit)}
        for patient, count, last_visit in db.execute(statement)
    ]
