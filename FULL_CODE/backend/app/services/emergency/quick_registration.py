"""Emergency quick registration.

An emergency assistance request is stored immediately with no identity, age, documents,
voice, OCR or model inference. It notifies staff and records the time. It is NOT a
triage decision: completing the intake later runs the normal safety rules and model,
and a nurse makes the decision.
"""
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...models import EmergencyRequest, Patient, Visit, utcnow
from ...schemas import VisitCreateInput
from backend.app.services.patients.visits import (
    audit,
    create_visit,
    find_patient,
    register_patient,
)

ALPHABET = "ACDEFGHJKLMNPQRTUVWXY3479"  # no 0/O, 1/I, 2/Z, 5/S, 8/B confusions when read aloud


class RateLimiter:
    """Small in-process sliding window used for the unauthenticated patient portal."""

    def __init__(self, limit: int, seconds: float):
        self.limit, self.seconds = limit, seconds
        self.hits: dict[str, deque] = {}
        self.lock = Lock()

    def allow(self, key: str) -> bool:
        now = monotonic()
        with self.lock:
            window = self.hits.setdefault(key, deque())
            while window and now - window[0] > self.seconds:
                window.popleft()
            if len(window) >= self.limit:
                return False
            window.append(now)
            if len(self.hits) > 10000:  # bound memory
                self.hits = {k: v for k, v in self.hits.items() if v}
            return True


def session_hash(session_key: str) -> str:
    import hashlib
    return hashlib.sha256(session_key.encode()).hexdigest()


def new_reference() -> str:
    return "EMR-" + "".join(secrets.choice(ALPHABET) for _ in range(6))


def lock_request(db: Session, reference: str) -> EmergencyRequest:
    """Row lock in PostgreSQL / write lock in SQLite, as services.patients.visits.lock_visit does."""
    result = db.execute(
        update(EmergencyRequest).where(EmergencyRequest.reference == reference.upper())
        .values(repeat_count=EmergencyRequest.repeat_count).execution_options(synchronize_session=False)
    )
    if not result.rowcount:
        raise HTTPException(404, "Emergency request not found.")
    db.expire_all()
    return find_request(db, reference)


def find_request(db: Session, reference: str) -> EmergencyRequest:
    item = db.scalar(select(EmergencyRequest).where(EmergencyRequest.reference == reference.upper()))
    if item is None:
        raise HTTPException(404, "Emergency request not found.")
    return item


def patient_open_request(requester_key: str):
    # The SHA-256 hex digest fits varchar(64) exactly. Older SQLite databases
    # may still contain the overlong, prefixed key. Find both by session.
    return select(EmergencyRequest).where(
        EmergencyRequest.requester_key == requester_key, EmergencyRequest.open_key.is_not(None),
        EmergencyRequest.source == "patient_portal",
    )


def open_request(db: Session, *, source: str, open_key: str, conditions: list[str], location: str,
                 request_key: str | None, actor_id: int | None, requester_key: str | None = None,
                 may_create=lambda: True) -> tuple[EmergencyRequest, bool]:
    """Create a request, or return the open one for the same key (no new alert). Returns (request, created)."""
    def existing():
        if requester_key:
            return db.scalar(patient_open_request(requester_key))
        found = db.scalar(select(EmergencyRequest).where(EmergencyRequest.open_key == open_key))
        if found is None and request_key:
            found = db.scalar(select(EmergencyRequest).where(EmergencyRequest.request_key == request_key))
        return found

    found = existing()
    if found is not None:
        found.repeat_count += 1
        found.last_pressed_at = utcnow()
        found.conditions = sorted(set(found.conditions) | set(conditions))
        if location and not found.location:
            found.location = location
        db.commit()
        return found, False
    if not may_create():
        raise HTTPException(429, "Too many help requests from this device. Ask any staff member for help now.")
    for _ in range(5):
        item = EmergencyRequest(
            reference=new_reference(), source=source, open_key=open_key, request_key=request_key,
            requester_key=requester_key,
            conditions=sorted(set(conditions)), location=location, created_by=actor_id,
        )
        db.add(item)
        try:
            db.flush()
            audit(db, actor_id, "emergency_request_created", None, reference=item.reference, source=source,
                  conditions=item.conditions)
            db.commit()
            return item, True
        except IntegrityError:
            db.rollback()
            found = existing()  # a concurrent press with the same key won the race
            if found is not None:
                return found, False
    raise HTTPException(503, "The emergency request could not be stored. Ask any staff member for help now.")


def acknowledge(db: Session, item: EmergencyRequest, nurse_id: int) -> EmergencyRequest:
    if item.acknowledged_at is None:
        item.acknowledged_at = utcnow()
        item.acknowledged_by = nurse_id
        item.first_seen_at = item.first_seen_at or item.acknowledged_at
        audit(db, nurse_id, "emergency_request_acknowledged", item.visit_id, reference=item.reference)
        db.commit()
    return item


def resolve(db: Session, item: EmergencyRequest, nurse_id: int, resolution: str) -> EmergencyRequest:
    if item.resolved_at is not None:
        return item
    if resolution == "linked_visit" and item.visit_id is None:
        raise HTTPException(409, "No visit is linked to this request. Complete the emergency intake instead.")
    acknowledge(db, item, nurse_id)
    item.resolved_at = utcnow()
    item.resolution = resolution
    item.open_key = None
    audit(db, nurse_id, "emergency_request_resolved", item.visit_id, reference=item.reference, resolution=resolution)
    db.commit()
    return item


def register(db: Session, state, item: EmergencyRequest, data, nurse_id: int, verified_patient: Patient | None) -> Visit:
    """Create the visit for an emergency request with arrival = time the request was made.
    The caller must hold the request row lock (see lock_request)."""
    if item.visit_id is not None:
        raise HTTPException(409, "This emergency request already has a visit. Open the linked visit.")
    if verified_patient is not None:
        patient = verified_patient
    elif data.name:
        patient = register_patient(db, data.name)
    else:
        patient = register_patient(db, f"Unidentified {item.reference}")
        patient.identity_status = "unidentified"
    fields = VisitCreateInput.model_validate(data.model_dump(exclude={"name", "patient_code", "verification"}))
    visit = create_visit(db, state, patient, fields, nurse_id, arrival=item.created_at)
    item.visit_id = visit.id
    if item.acknowledged_at is None:
        item.acknowledged_at = utcnow()
        item.acknowledged_by = nurse_id
    item.resolved_at = utcnow()
    item.resolution = "registered"
    item.open_key = None
    audit(db, nurse_id, "emergency_request_registered", visit.id, reference=item.reference,
          identity=patient.identity_status)
    return visit


def link_patient_visit(db: Session, session_key: str, visit: Visit) -> None:
    """A patient who asked for help and then finished check-in: link the visit to the open request."""
    item = db.scalar(patient_open_request(session_hash(session_key)))
    if item is not None and item.visit_id is None:
        item.visit_id = visit.id


def reconcile(db: Session, item: EmergencyRequest, target: Patient, nurse_id: int) -> Visit:
    """Move the visit of an unidentified emergency patient onto a verified existing record."""
    if item.visit_id is None:
        raise HTTPException(409, "Complete the emergency intake before linking an existing record.")
    visit = db.get(Visit, item.visit_id)
    provisional = db.get(Patient, visit.patient_id)
    if provisional.identity_status != "unidentified":
        raise HTTPException(409, "This visit already belongs to an identified patient.")
    if target.id == provisional.id or target.identity_status != "registered":
        raise HTTPException(422, "Select a registered patient record.")
    visit.patient_id = target.id
    provisional.identity_status = "merged"
    provisional.merged_into_id = target.id
    audit(db, nurse_id, "emergency_patient_reconciled", visit.id, reference=item.reference,
          provisional=provisional.code, patient=target.code)
    db.commit()
    return visit


__all__ = ["RateLimiter", "session_hash", "lock_request", "find_request", "open_request", "acknowledge", "resolve", "register",
           "link_patient_visit", "reconcile", "find_patient"]
