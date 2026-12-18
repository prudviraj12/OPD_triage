from datetime import datetime, time, timedelta, timezone
from statistics import median
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend.app.models import Assessment, AuditLog, Complaint, Department, EmergencyAlert, Intake, NurseDecision, Patient, Visit, utc_stamp, utcnow
from backend.app.services.assessments.catalog import STATUSES, WAITING
from backend.app.services.patients.visits import alert_data, visit_data

HOSPITAL_TZ = ZoneInfo("Asia/Kolkata")
ACTIVITY_LABELS = {
    "visit_registered": "Intake registered",
    "intake_revised": "Intake updated",
    "nurse_decision_saved": "Nurse decision saved",
    "consultation_status_changed": "Consultation updated",
}


def local_day_start(days_ago: int = 0) -> datetime:
    current = datetime.now(HOSPITAL_TZ).date() - timedelta(days=days_ago)
    return datetime.combine(current, time.min, tzinfo=HOSPITAL_TZ).astimezone(timezone.utc).replace(tzinfo=None)


def elapsed_minutes(start: datetime, end: datetime) -> int:
    return max(0, int((end - start).total_seconds() // 60))


def queue(db: Session, query="", priority=None, department=None, status=None, scope="waiting", limit=50, offset=0, sort="priority"):
    unacknowledged = select(EmergencyAlert.id).where(
        EmergencyAlert.visit_id == Visit.id, EmergencyAlert.acknowledged_at.is_(None)
    ).exists()
    recommendation = select(Assessment.priority).where(Assessment.visit_id == Visit.id).order_by(Assessment.id.desc()).limit(1).correlate(Visit).scalar_subquery()
    effective = case((Visit.status == "emergency_assessment_required", recommendation),else_=Visit.priority)
    position = case(
        (unacknowledged | (Visit.status == "emergency_assessment_required"), 0),
        (Visit.status == "under_consultation", 7),
        (Visit.status == "completed", 8),
        (Visit.status == "manual_review_required", 1), (Visit.priority == 1, 1), (Visit.priority == 2, 2),
        (Visit.priority.is_(None), 3), else_=Visit.priority + 1,
    )
    statement = (
        select(Visit, Patient, Department, Intake.age, Complaint.language, unacknowledged, effective)
        .join(Patient, Patient.id == Visit.patient_id)
        .outerjoin(Department, Department.id == Visit.department_id)
        .join(Intake, (Intake.visit_id == Visit.id) & (Intake.revision == Visit.revision))
        .join(Complaint, Complaint.intake_id == Intake.id)
    )
    if status:
        statement = statement.where(Visit.status == status)
    elif scope == "waiting":
        statement = statement.where(Visit.status.in_(WAITING))
    if query:
        statement = statement.where(Patient.name.icontains(query, autoescape=True) | Patient.code.icontains(query, autoescape=True))
    if priority:
        statement = statement.where(effective == priority)
    if department:
        statement = statement.where(Department.name == department)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    ordering = {
        "priority": (position, case((Visit.status == "emergency_assessment_required", effective), else_=0), Visit.arrival, Visit.id),
        "newest": (Visit.arrival.desc(), Visit.id.desc()),
        "oldest": (Visit.arrival, Visit.id),
    }
    rows = db.execute(statement.order_by(*ordering[sort]).limit(limit).offset(offset))
    now = utcnow()
    return {
        "total": total, "items": [{
            **visit_data(visit, patient, ward), "age": age, "language": language,
            "queue_priority": queue_priority, "has_open_alert": open_alert, "waiting_minutes": elapsed_minutes(visit.arrival, visit.consultation_at or now),
        } for visit, patient, ward, age, language, open_alert, queue_priority in rows],
    }


def alerts(db: Session, acknowledged: bool | None, limit: int, offset: int = 0):
    statement = (
        select(EmergencyAlert, Visit, Patient).join(Visit, Visit.id == EmergencyAlert.visit_id)
        .join(Patient, Patient.id == Visit.patient_id)
    )
    if acknowledged is not None:
        statement = statement.where(
            EmergencyAlert.acknowledged_at.is_not(None) if acknowledged else EmergencyAlert.acknowledged_at.is_(None)
        )
    count = db.scalar(select(func.count()).select_from(statement.subquery()))
    rows = db.execute(
        statement.order_by(EmergencyAlert.acknowledged_at.is_not(None), EmergencyAlert.created_at.desc(), EmergencyAlert.id.desc())
        .limit(limit).offset(offset)
    )
    return {"items": [alert_data(alert, visit, patient) for alert, visit, patient in rows], "total": count}


def analytics(db: Session, days: int):
    beginning = local_day_start(days - 1)
    rows = list(db.execute(
        select(Visit, Department.name).outerjoin(Department, Department.id == Visit.department_id)
        .where(Visit.arrival >= beginning)
    ))
    today = datetime.now(HOSPITAL_TZ).date()
    volumes = {(today - timedelta(days=step)).isoformat(): 0 for step in reversed(range(days))}
    triage = {str(level): 0 for level in range(1, 6)}
    departments: dict[str, int] = {}
    waits = []
    for visit, department in rows:
        date = visit.arrival.replace(tzinfo=timezone.utc).astimezone(HOSPITAL_TZ).date().isoformat()
        if date in volumes:
            volumes[date] += 1
        if visit.priority:
            triage[str(visit.priority)] += 1
        if department:
            departments[department] = departments.get(department, 0) + 1
        if visit.consultation_at:
            waits.append(elapsed_minutes(visit.arrival, visit.consultation_at))
    alert_query = select(func.count(EmergencyAlert.id)).where(EmergencyAlert.created_at >= beginning)
    # Historical manual-review counts use saved assessments, including visits subsequently resolved.
    manual = db.scalar(select(func.count(func.distinct(Assessment.visit_id))).where(
        Assessment.created_at >= beginning, Assessment.status == "abstained",
    ))
    return {
        "total": len(rows), "triage": triage, "departments": departments,
        "volume": [{"date": date, "visits": count} for date, count in volumes.items()],
        "waiting": {"median_minutes": median(waits) if waits else None, "visits": len(waits), "longest_minutes": max(waits, default=None)},
        "emergency_alerts": db.scalar(alert_query), "manual_reviews": manual,
    }


def dashboard(db: Session):
    today = local_day_start()
    since_today = Visit.arrival >= today

    def count_visits(*criteria):
        return db.scalar(select(func.count(Visit.id)).where(*criteria))

    summaries = analytics(db, 1)
    recent = alerts(db, None, 4)
    open_alert_count = db.scalar(select(func.count(EmergencyAlert.id)).where(EmergencyAlert.acknowledged_at.is_(None)))
    assessments_completed = db.scalar(select(func.count(func.distinct(NurseDecision.visit_id))).where(
        NurseDecision.created_at >= today,
    ))
    recent_activity = db.execute(
        select(AuditLog, Patient.name).join(Visit, Visit.id == AuditLog.visit_id)
        .join(Patient, Patient.id == Visit.patient_id)
        .where(AuditLog.action.in_(ACTIVITY_LABELS), AuditLog.created_at >= today)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(5)
    )
    return {
        "counts": {
            "total": count_visits(since_today), "waiting": count_visits(Visit.status.in_(WAITING)),
            "emergency": count_visits(Visit.status == "emergency_assessment_required"),
            "manual": count_visits(Visit.status == "manual_review_required"),
            "consultation": count_visits(Visit.status == "under_consultation"),
            "completed": count_visits(Visit.completed_at >= today),
            "assessed": assessments_completed,
        },
        "activity": [{
            "id": event.id, "visit_id": event.visit_id, "name": name, "created_at": utc_stamp(event.created_at),
            "label": STATUSES.get(event.details.get("status"), ACTIVITY_LABELS[event.action]),
        } for event, name in recent_activity],
        "queue": queue(db, limit=7), "alerts": recent["items"], "open_alerts": open_alert_count,
        "triage": summaries["triage"], "departments": summaries["departments"], "updated_at": utc_stamp(utcnow()),
    }
