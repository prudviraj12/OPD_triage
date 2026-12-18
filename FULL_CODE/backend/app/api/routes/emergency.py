"""Emergency assistance: patient or nurse requests help without completing registration."""
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.schemas.emergency import (
    EmergencyRegistration,
    EmergencyRequestInput,
    EmergencyResolution,
    Reconciliation,
)
from backend.app.models import EmergencyRequest, User, Visit
from backend.app.services.patients import identity
from backend.app.services.emergency import quick_registration as quick
from backend.app.services.emergency.notification import confirm_delivery, patient_status, request_data, staff_feed
from backend.app.services.patients.visits import (
    current_intake,
    find_patient,
    record_sources,
    visit_detail,
)
from backend.app.api.dependencies import Db, Nurse, Staff
from .patient import ACTOR, session_key

router = APIRouter(prefix="/api/emergency", tags=["Emergency assistance"])
PORTAL_LIMIT = quick.RateLimiter(limit=5, seconds=600)


patient_router = APIRouter(prefix="/api/check-in/emergency", tags=["Emergency assistance"])


@router.post("/requests", status_code=201)
def nurse_request(data: EmergencyRequestInput, response: Response, db: Db, nurse: Nurse):
    """A nurse raises an emergency for a patient with no registration. request_key de-duplicates retries."""
    key = str(data.request_key or uuid4())
    item, created = quick.open_request(
        db, source="nurse", open_key="nurse:" + key, conditions=data.conditions, location=data.location,
        request_key=key, actor_id=nurse.id,
    )
    response.status_code = 201 if created else 200
    return {"request": request_data(db, item), "created": created}


@patient_router.post("", status_code=201)
def patient_request(data: EmergencyRequestInput, request: Request, response: Response, db: Db):
    """Store a patient's help request immediately (no form needed). Repeat presses return the open request."""
    session = session_key(request)
    if not session:
        raise HTTPException(401, "Your browser blocked the help request. Ask any staff member for help now.")
    actor = db.scalar(select(User).where(User.username == ACTOR, User.role == "intake_service"))
    hashed = quick.session_hash(session)
    client = request.client.host if request.client else "unknown"
    item, created = quick.open_request(
        db, source="patient_portal", open_key=hashed, conditions=data.conditions,
        location=data.location, request_key=None, actor_id=actor.id if actor else None, requester_key=hashed,
        may_create=lambda: PORTAL_LIMIT.allow(client),
    )
    response.status_code = 201 if created else 200
    return {"request": patient_status(item), "created": created}


@patient_router.get("")
def my_request(request: Request, db: Db):
    session = session_key(request)
    if not session:
        return {"request": None}
    item = db.scalar(select(EmergencyRequest).where(EmergencyRequest.requester_key == quick.session_hash(session))
                     .order_by(EmergencyRequest.id.desc()).limit(1))
    return {"request": patient_status(item)}


@router.get("/requests")
def feed(db: Db, staff: Staff, include_resolved: bool = False, limit: int = Query(50, ge=1, le=200)):
    return staff_feed(db, include_resolved=include_resolved, limit=limit)


@router.post("/requests/{reference}/received", status_code=204)
def received(reference: str, db: Db, nurse: Nurse):
    confirm_delivery(db, reference)


@router.post("/requests/{reference}/acknowledge")
def acknowledge(reference: str, db: Db, nurse: Nurse):
    item = quick.lock_request(db, reference)
    return request_data(db, quick.acknowledge(db, item, nurse.id))


@router.post("/requests/{reference}/resolve")
def resolve(reference: str, data: EmergencyResolution, db: Db, nurse: Nurse):
    item = quick.lock_request(db, reference)
    return request_data(db, quick.resolve(db, item, nurse.id, data.resolution))


@router.post("/requests/{reference}/register", status_code=201)
def register(reference: str, data: EmergencyRegistration, request: Request, db: Db, nurse: Nurse):
    """Complete the intake for an emergency request. Runs the normal safety rules and model."""
    item = quick.lock_request(db, reference)
    if item.visit_id is not None:
        db.rollback()
        visit = db.get(Visit, quick.find_request(db, reference).visit_id)
        return {**visit_detail(db, visit), "already_registered": True}
    patient = None
    if data.patient_code:
        identity.require(request.app.state.settings.secret, data.verification, data.patient_code, nurse.id)
        patient = find_patient(db, data.patient_code)
    try:
        visit = quick.register(db, request.app.state, item, data, nurse.id, patient)
        record_sources(db, current_intake(db, visit).id, data.provenance, nurse.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This emergency request was registered by another nurse. Refresh the list.") from None
    return {**visit_detail(db, visit), "already_registered": False}


@router.post("/requests/{reference}/reconcile")
def reconcile(reference: str, data: Reconciliation, request: Request, db: Db, nurse: Nurse):
    identity.require(request.app.state.settings.secret, data.verification, data.patient_code, nurse.id)
    item = quick.lock_request(db, reference)
    visit = quick.reconcile(db, item, find_patient(db, data.patient_code), nurse.id)
    return visit_detail(db, visit)
