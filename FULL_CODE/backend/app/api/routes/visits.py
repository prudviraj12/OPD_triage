import hashlib
import json

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.models import NurseDecision, Visit, utcnow
from backend.app.schemas import AssessRequest, DecisionInput, EarlyCheck, OfficialIntake, IntakeInput, Reassessment, Registration, StatusInput, VisitCreateInput
from backend.app.services.assessments.assessment import assess
from backend.app.services.assessments.language import LABELS
from backend.app.services.patients.visits import (
    add_intake,
    audit,
    create_visit,
    current_intake,
    ensure_department,
    find_patient,
    find_visit,
    intake_data,
    lock_visit,
    match_revision,
    newest_assessment,
    patient_history,
    patient_search,
    record_sources,
    register_patient,
    store_assessment,
    store_emergency,
    unacknowledged,
    visit_detail,
)
from backend.app.api.dependencies import Db, Nurse, Staff

router = APIRouter(prefix="/api", tags=["Patient intake and assessment"])


@router.post("/intake/emergency-check")
def emergency_check(data: EarlyCheck, request: Request, _: Staff):
    flags = request.app.state.rules.check(data)
    return {"emergency": bool(flags), "flags": flags, "rule_version": request.app.state.rules.version}


@router.post("/intake/h1-assessment")
def official_assessment(data: OfficialIntake, request: Request, _: Nurse):
    """Assess one synthetic H1 visit without creating a patient identity."""
    from ml.inference.predictor import decide
    result = decide([data.model_dump()], request.app.state.models.get)[0]
    return {"visit_id":data.visit_id,"triage_level":result["priority"] or "ABSTAIN",
            "department":result["department"],"red_flags":result["red_flags"],
            "confidence":result["confidence"],"measurements":result["audit"],
            "rules":result["evidence"],"reasons":result["reasons"]}


@router.get("/patients")
def search_patients(db: Db, _: Staff, q: str = Query("", max_length=100), limit: int = Query(30, ge=1, le=100)):
    return {"items": patient_search(db, q.strip(), limit)}


def submit_visit(data: VisitCreateInput, request: Request, db: Db, nurse: Nurse, patient_code: str | None = None):
    actor = nurse.id
    request_key = str(data.request_key) if data.request_key else None
    digest = None
    if request_key:
        values = data.model_dump(mode="json", exclude={"request_key"})
        values["vitals"]["unavailable"] = sorted(data.vitals.unavailable)
        identity = json.dumps([patient_code, values], ensure_ascii=False, sort_keys=True).encode("utf-8")
        digest = hashlib.sha256(identity).hexdigest()

    def prior_submission():
        existing = db.scalar(select(Visit).where(Visit.creation_key == request_key))
        if existing is not None and (existing.created_by != actor or existing.creation_digest != digest):
            raise HTTPException(409, "This intake form was already saved. Open the queue to review the recorded visit.")
        return existing

    existing = prior_submission() if request_key else None
    if existing is not None:
        return visit_detail(db, existing)
    scenario = data.demo_scenario if isinstance(data, Registration) else None
    try:
        patient = find_patient(db, patient_code) if patient_code else register_patient(
            db, data.name, getattr(data, "date_of_birth", None))
        visit = create_visit(db, request.app.state, patient, data, actor, scenario,
                             creation_key=request_key, creation_digest=digest)
        record_sources(db, current_intake(db, visit).id, data.provenance, actor)
        db.commit()
    except IntegrityError:
        db.rollback()
        visit = prior_submission() if request_key else None
        if visit is None:
            raise
    return visit_detail(db, visit)


@router.post("/patients", status_code=201)
def register(data: Registration, request: Request, db: Db, nurse: Nurse):
    if data.demo_scenario and not request.app.state.settings.demo_enabled:
        raise HTTPException(403, "Demonstration scenarios are disabled.")
    return submit_visit(data, request, db, nurse)


@router.get("/patients/{code}")
def history(code: str, db: Db, _: Staff):
    return patient_history(db, find_patient(db, code))


@router.post("/patients/{code}/visits", status_code=201)
def returning_visit(code: str, data: VisitCreateInput, request: Request, db: Db, nurse: Nurse):
    return submit_visit(data, request, db, nurse, code.upper())


@router.get("/visits/{visit_id}")
def read_visit(visit_id: int, db: Db, _: Staff):
    return visit_detail(db, find_visit(db, visit_id))


@router.post("/visits/{visit_id}/assess")
def assess_visit(visit_id: int, data: AssessRequest, request: Request, db: Db, nurse: Nurse):
    if data.confirmed_symptoms is not None and set(data.confirmed_symptoms) - set(LABELS):
        raise HTTPException(422, "Select symptoms from the symptom checklist.")
    state = request.app.state
    actor = nurse.id
    visit = find_visit(db, visit_id)
    match_revision(visit, data.revision)
    if visit.priority is not None or visit.status == "completed":
        raise HTTPException(409, "Start a reassessment to update a visit with a saved nurse decision.")
    intake = current_intake(db, visit)
    previous = newest_assessment(db, intake.id)
    if previous and not data.retry and data.confirmed_symptoms is None:
        return visit_detail(db, visit)
    fields = IntakeInput.model_validate(intake_data(db, intake))
    scenario = visit.demo_scenario
    previous_id = previous.id if previous else None
    snapshot_id = intake.id
    flags = state.rules.check(fields, data.confirmed_symptoms or ())
    if flags or unacknowledged(db, visit.id):
        db.rollback()
        visit = lock_visit(db, visit_id)
        match_revision(visit, data.revision)
        if visit.priority is not None:
            raise HTTPException(409, "A nurse decision was saved while this visit was open.")
        intake = current_intake(db, visit)
        existing = newest_assessment(db, intake.id)
        if existing and existing.status == "emergency" and data.confirmed_symptoms is None:
            db.rollback()
            return visit_detail(db, find_visit(db, visit_id))
        if store_emergency(db, state, visit, intake, fields, actor, flags, data.confirmed_symptoms):
            db.commit()
            return visit_detail(db, visit)
    db.rollback()
    result = assess(fields, state.rules, state.complaints, state.models, [], data.confirmed_symptoms, scenario)
    visit = lock_visit(db, visit_id)
    match_revision(visit, data.revision)
    if visit.priority is not None:
        raise HTTPException(409, "A nurse decision was saved while the assessment was running.")
    latest = newest_assessment(db, snapshot_id)
    if latest and latest.id != previous_id:
        if not data.retry and data.confirmed_symptoms is None:
            db.rollback()
            return visit_detail(db, find_visit(db, visit_id))
        raise HTTPException(409, "A newer assessment was saved. Review it before trying again.")
    store_assessment(db, visit, current_intake(db, visit), actor, result)
    db.commit()
    return visit_detail(db, visit)


@router.post("/visits/{visit_id}/reassess")
def reassess_visit(visit_id: int, data: Reassessment, request: Request, db: Db, nurse: Nurse):
    visit = lock_visit(db, visit_id)
    match_revision(visit, data.revision)
    if visit.status == "completed":
        raise HTTPException(409, "Create a new visit to assess a returning patient.")
    visit.revision += 1
    visit.priority = None
    visit.department_id = None
    visit.status = "awaiting_assessment"
    visit.demo_scenario = None
    intake = add_intake(db, request.app.state, visit, data, nurse.id)
    record_sources(db, intake.id, data.provenance, nurse.id)
    audit(db, nurse.id, "intake_revised", visit.id, revision=visit.revision)
    db.commit()
    return visit_detail(db, visit)


@router.post("/visits/{visit_id}/decision")
def decide(visit_id: int, data: DecisionInput, db: Db, nurse: Nurse):
    visit = lock_visit(db, visit_id)
    match_revision(visit, data.revision)
    if visit.status == "completed":
        raise HTTPException(409, "This visit is complete. Create a new visit for a new assessment.")
    intake = current_intake(db, visit)
    assessment = newest_assessment(db, intake.id)
    if data.assessment_id is not None and (assessment is None or data.assessment_id != assessment.id):
        raise HTTPException(409, "A newer recommendation is available. Refresh the visit.")
    if data.action == "approve":
        if assessment is None or assessment.priority is None or assessment.department_id is None:
            raise HTTPException(422, "Provide a manual decision for an assessment that abstained.")
        priority, department_id = assessment.priority, assessment.department_id
    else:
        priority, department_id = data.priority, ensure_department(db, data.department).id
    open_alerts = unacknowledged(db, visit.id)
    if open_alerts and (assessment is None or priority != assessment.priority or department_id != assessment.department_id):
        raise HTTPException(409, "Acknowledge the emergency alerts before changing the emergency priority or department.")
    db.add(NurseDecision(
        visit_id=visit.id, intake_id=intake.id, nurse_id=nurse.id,
        assessment_id=assessment.id if assessment else None, action=data.action,
        priority=priority, department_id=department_id, reason=data.reason,
    ))
    visit.priority = priority
    visit.department_id = department_id
    if open_alerts:
        visit.status = "emergency_assessment_required"
    elif visit.status != "under_consultation":
        visit.status = "awaiting_consultation"
    audit(db, nurse.id, "nurse_decision_saved", visit.id, result=data.action, priority=priority)
    db.commit()
    return visit_detail(db, visit)


@router.patch("/visits/{visit_id}/status")
def set_status(visit_id: int, data: StatusInput, db: Db, nurse: Nurse):
    visit = lock_visit(db, visit_id)
    if visit.status == data.status:
        db.rollback()
        return visit_detail(db, find_visit(db, visit_id))
    allowed = {
        "awaiting_consultation": {"under_consultation"},
        "under_consultation": {"awaiting_consultation", "completed"},
    }
    if data.status not in allowed.get(visit.status, set()) or visit.priority is None or unacknowledged(db, visit.id):
        raise HTTPException(409, "A nurse decision and acknowledgement of emergency alerts are required before consultation.")
    visit.status = data.status
    if data.status == "under_consultation" and visit.consultation_at is None:
        visit.consultation_at = utcnow()
    if data.status == "completed":
        visit.completed_at = utcnow()
    audit(db, nurse.id, "consultation_status_changed", visit.id, status=data.status)
    db.commit()
    return visit_detail(db, visit)


@router.get("/visits/{visit_id}/alerts")
def visit_alerts(visit_id: int, db: Db, _: Staff):
    return {"items": visit_detail(db, find_visit(db, visit_id))["alerts"]}
