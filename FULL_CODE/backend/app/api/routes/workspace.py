import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select

from backend.app.models import Department, EmergencyAlert, Patient, Visit, utcnow
from backend.app.schemas import VisitStatus
from backend.app.services.assessments.catalog import (
    DEPARTMENTS,
    DEMO_NOTICE,
    STATUSES,
    TARGETS,
    WAITING,
)
from backend.app.services.assessments.language import LABELS
from backend.app.services.reporting.reporting import alerts, analytics, dashboard, queue
from backend.app.services.patients.visits import alert_data, audit, lock_visit, unacknowledged
from backend.app.api.dependencies import Account, Db, Nurse, Staff

router = APIRouter(prefix="/api", tags=["Nurse workspace"])


@router.get("/meta")
def meta(request: Request, db: Db, _: Staff):
    settings = request.app.state.settings
    return {
        "levels": request.app.state.levels, "statuses": STATUSES, "symptoms": LABELS,
        "departments": list(DEPARTMENTS),
        "notice": DEMO_NOTICE, "demo_enabled": settings.demo_enabled,
        "database": request.app.state.engine.dialect.name,
    }


@router.get("/demo-cases")
def demo_cases(request: Request, _: Staff):
    if not request.app.state.settings.demo_enabled:
        raise HTTPException(404, "Demonstration scenarios are disabled.")
    from backend.app.demo.cases import CASES

    return {"items": CASES}


@router.get("/queue")
def patient_queue(
    db: Db, _: Staff, q: str = Query("", max_length=100),
    priority: int | None = Query(None, ge=1, le=5), department: str | None = Query(None, max_length=100),
    status: VisitStatus | None = None, scope: Literal["waiting", "all"] = "waiting",
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    sort: Literal["priority", "newest", "oldest"] = "priority",
):
    return queue(db, q.strip(), priority, department, status, scope, limit, offset, sort)


@router.get("/alerts")
def emergency_alerts(
    db: Db, _: Staff, acknowledged: bool | None = None,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
):
    return alerts(db, acknowledged, limit, offset)


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge(alert_id: int, db: Db, nurse: Nurse):
    record = db.get(EmergencyAlert, alert_id)
    if record is None:
        raise HTTPException(404, "Alert not found.")
    visit = lock_visit(db, record.visit_id)
    if record.acknowledged_at is None:
        record.acknowledged_at = utcnow()
        record.acknowledged_by = nurse.id
        db.flush()
        if visit.priority is not None and visit.status == "emergency_assessment_required" and not unacknowledged(db, visit.id):
            visit.status = "awaiting_consultation"
        audit(db, nurse.id, "emergency_alert_acknowledged", visit.id, alert_id=record.id)
    db.commit()
    return alert_data(record, visit, db.get(Patient, visit.patient_id))


@router.get("/dashboard")
def main_dashboard(db: Db, _: Staff):
    return dashboard(db)


@router.get("/analytics")
def workspace_analytics(db: Db, _: Account, days: int = Query(7, ge=1, le=30)):
    counts = dict(db.execute(select(Visit.status, func.count(Visit.id)).where(
        Visit.status.in_(WAITING)).group_by(Visit.status)).all())
    return {**analytics(db, days), "queue_now": {status: counts.get(status, 0) for status in WAITING}}


@router.get("/model-evaluation")
def evaluation(request: Request, _: Account):
    from ml.data_processing.official_data import REPORT, SIMULATION_REPORT
    def load(path):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
    report = load(REPORT)
    if report:
        report = {k:report[k] for k in ("source","evaluated_at","baseline","validation","holdout_dates")}
        for label in ("baseline","validation"):
            for key in ("missed_emergency_examples","missing_prediction_examples"):
                report[label].pop(key,None)
    return {"report":report, "simulation":load(SIMULATION_REPORT)}
