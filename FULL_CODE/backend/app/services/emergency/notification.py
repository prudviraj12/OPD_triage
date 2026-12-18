"""Staff notification for emergency assistance requests.

Delivery is confirmed, not assumed: a request counts as delivered only when an authenticated
clinical staff client has fetched the open-request feed after the request was stored
(``first_seen_at``). The patient view shows "staff notified" only from that timestamp.
"""
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ...models import EmergencyRequest, Patient, User, Visit, utc_stamp, utcnow
from ...intake_schemas.emergency import CONDITION_LABELS


def request_data(db: Session, item: EmergencyRequest, now=None) -> dict:
    now = now or utcnow()
    visit = db.get(Visit, item.visit_id) if item.visit_id else None
    patient = db.get(Patient, visit.patient_id) if visit else None
    nurse = db.get(User, item.acknowledged_by) if item.acknowledged_by else None
    return {
        "reference": item.reference, "source": item.source,
        "conditions": [{"id": key, "label": CONDITION_LABELS.get(key, key)} for key in item.conditions],
        "location": item.location, "repeat_count": item.repeat_count,
        "created_at": utc_stamp(item.created_at), "last_pressed_at": utc_stamp(item.last_pressed_at),
        "first_seen_at": utc_stamp(item.first_seen_at),
        "acknowledged_at": utc_stamp(item.acknowledged_at), "acknowledged_by": nurse.display_name if nurse else None,
        "resolved_at": utc_stamp(item.resolved_at), "resolution": item.resolution,
        "waiting_seconds": int((now - item.created_at).total_seconds()),
        "visit": {"id": visit.id, "status": visit.status, "patient_code": patient.code, "name": patient.name,
                  "identity_status": patient.identity_status} if visit else None,
    }


def staff_feed(db: Session, mark_delivered: bool, include_resolved: bool = False, limit: int = 50) -> dict:
    """Return the request feed. When a nurse (who can act on it) fetches it, stamp first delivery."""
    now = utcnow()
    if mark_delivered:
        db.execute(
            update(EmergencyRequest).where(EmergencyRequest.first_seen_at.is_(None))
            .values(first_seen_at=now).execution_options(synchronize_session=False)
        )
        db.commit()
    statement = select(EmergencyRequest)
    if not include_resolved:
        statement = statement.where(EmergencyRequest.resolved_at.is_(None))
    rows = db.scalars(statement.order_by(
        EmergencyRequest.acknowledged_at.is_not(None), EmergencyRequest.created_at.desc(),
    ).limit(limit)).all()
    open_count = sum(1 for row in rows if row.acknowledged_at is None and row.resolved_at is None)
    return {"items": [request_data(db, row, now) for row in rows], "unacknowledged": open_count}


def patient_status(item: EmergencyRequest | None) -> dict | None:
    """Minimal status for the requesting patient: no staff names, no clinical data."""
    if item is None:
        return None
    return {
        "reference": item.reference, "created_at": utc_stamp(item.created_at),
        "staff_notified": item.first_seen_at is not None, "staff_notified_at": utc_stamp(item.first_seen_at),
        "acknowledged": item.acknowledged_at is not None, "resolved": item.resolved_at is not None,
    }
