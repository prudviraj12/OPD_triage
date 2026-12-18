import argparse
import os
import secrets
from datetime import timedelta

from sqlalchemy import func, select

from backend.app.api.routes.patient import ACTOR
from backend.app.core.config import WORK, Settings
from backend.app.core.security import PASSWORDS
from backend.app.services.assessments.assessment import assess
from backend.app.services.assessments.catalog import DEPARTMENTS
from backend.app.services.patients.visits import (
    audit,
    create_visit,
    current_intake,
    ensure_department,
    newest_assessment,
    register_patient,
    store_assessment,
)
from backend.app.services.reporting.reporting import local_day_start

from ..main import create_app
from ..models import (
    AuditLog,
    Department,
    EmergencyAlert,
    NurseDecision,
    User,
    Visit,
    utcnow,
)
from ..schemas import IntakeInput, Registration
from .cases import CASES, VITALS

DEMO_USER = "demo.nurse"
DEMO_ACCOUNTS = (DEMO_USER, "demo.management")
# The demo password is never stored in the source. It comes from OPD_DEMO_PASSWORD (project-root .env)
# or is generated once per machine and kept in the git-ignored .opd folder.
CREDENTIALS = WORK / "demo-credentials.txt"


def demo_password(new: bool = False) -> str:
    configured = os.getenv("OPD_DEMO_PASSWORD", "").strip()
    if configured:
        return configured
    if not new and CREDENTIALS.is_file():
        for line in CREDENTIALS.read_text(encoding="utf-8").splitlines():
            if line.startswith("password: "):
                return line.removeprefix("password: ").strip()
    password = secrets.token_urlsafe(12)
    CREDENTIALS.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS.write_text(
        "Local fictional demo accounts. Do not share or commit this file.\n"
        f"accounts: {', '.join(DEMO_ACCOUNTS)}\npassword: {password}\n",
        encoding="utf-8",
    )
    print(f"Generated a local demo password. It is saved in {CREDENTIALS}")
    return password

REGULAR = [
    ("Ishaan Verma", "Shortness of breath and cough.", 64, 2, "Emergency/Casualty"),
    ("Ananya Rao", "I have fever and headache.", 31, 3, "General Medicine"),
    ("Vihaan Reddy", "I have a sore throat.", 26, 4, "ENT"),
    ("Diya Kulkarni", "I have knee pain.", 42, 4, "Orthopaedics"),
    ("Kabir Mehta", "I have a runny nose.", 29, 5, "ENT"),
    ("Ira Joshi", "I have an itchy rash on my arm.", 37, 4, "Dermatology"),
    ("Maya Nair", "Abdominal pain and vomiting.", 51, 3, "General Medicine"),
    ("Dev Menon", "Chest pain when walking.", 56, 2, "Emergency/Casualty"),
    ("Tara Sen", "I have a skin rash.", 22, 4, "Dermatology"),
    ("Reyansh Shah", "Knee pain for a few days.", 48, 4, "Orthopaedics"),
]


def seed_catalog(db, emergency_department: str):
    if not db.scalar(select(User.id).where(User.username == ACTOR)):
        db.add(User(username=ACTOR, display_name="Patient check-in", role="intake_service",
                    password_hash="disabled", active=False))
    existing = set(db.scalars(select(Department.name)))
    for name in sorted(set(DEPARTMENTS) | {emergency_department}):
        if name not in existing:
            db.add(Department(name=name))
    db.flush()


def seed_demo(db, state):
    if not db.scalar(select(User.id).where(User.username == "demo.management")):
        db.add(User(username="demo.management", display_name="Demo Management", role="management",
                    password_hash=PASSWORDS.hash(demo_password())))
    nurse = db.scalar(select(User).where(User.username == DEMO_USER))
    if nurse is None:
        nurse = User(username=DEMO_USER, display_name="Demo Nurse", role="nurse",
                     password_hash=PASSWORDS.hash(demo_password()))
        db.add(nurse)
        db.flush()
    if db.scalar(select(func.count(Visit.id))):
        return
    now = utcnow()
    today = local_day_start()

    def add(sample, minutes, day=0, priority=None, department=None, status=None, patient=None):
        elapsed = (now - today).total_seconds() / 60
        arrival = now - timedelta(minutes=minutes if day else min(minutes, max(0, elapsed - 0.1)), days=day)
        data = Registration.model_validate(sample)
        patient = patient or register_patient(db, data.name)
        visit = create_visit(db, state, patient, data, nurse.id, data.demo_scenario, arrival=arrival)
        intake = current_intake(db, visit)
        intake.created_at = arrival
        assessment = newest_assessment(db, intake.id)
        if assessment is None:
            result = assess(data, state.rules, state.complaints, state.models, [])
            assessment = store_assessment(db, visit, intake, nurse.id, result)
        assessment.created_at = arrival
        for alert in db.scalars(select(EmergencyAlert).where(EmergencyAlert.visit_id == visit.id)):
            alert.created_at = arrival
            if status:
                alert.acknowledged_at = arrival + (now - arrival) / 20
                alert.acknowledged_by = nurse.id
        if priority and department:
            ward = ensure_department(db, department)
            decision = NurseDecision(
                visit_id=visit.id, intake_id=intake.id, nurse_id=nurse.id, assessment_id=assessment.id,
                action="manual", priority=priority, department_id=ward.id,
                reason="Fictional nurse assessment for the demonstration queue.",
                created_at=arrival + (now - arrival) / 20,
            )
            db.add(decision)
            visit.priority, visit.department_id, visit.status = priority, ward.id, status
            if status in {"under_consultation", "completed"}:
                visit.consultation_at = min(now, arrival + timedelta(minutes=6 + minutes % 19))
            if status == "completed":
                visit.completed_at = min(now, visit.consultation_at + timedelta(minutes=12))
            audit(db, nurse.id, "nurse_decision_saved", visit.id, result="manual", priority=priority)
        db.flush()
        for event in db.scalars(select(AuditLog).where(AuditLog.visit_id == visit.id)):
            event.created_at = arrival
        return patient

    add(CASES[0]["data"], 5)
    add(CASES[4]["data"], 21)
    add(CASES[5]["data"], 17)
    for index, (name, complaint, age, priority, department) in enumerate(REGULAR):
        sample = {
            "name": name, "complaint": complaint, "age": age, "language": "en", "severity": max(1, 8 - priority),
            "duration_hours": 12 + index * 5, "vitals": VITALS,
        }
        status = "awaiting_consultation" if index < 5 else "under_consultation" if index < 7 else "completed"
        patient = add(sample, 12 + index * 6, priority=priority, department=department, status=status)
        add(sample, 66 + index * 3, 1 + index % 6, priority, department, "completed", patient=patient)
        if index < 6:
            add(sample, 90 + index * 5, 1 + (index + 2) % 6, priority, department, "completed", patient=patient)
    add(CASES[6]["data"], 43, 2, 1, "Emergency/Casualty", "completed")
    audit(db, nurse.id, "fictional_workspace_seeded")


def main():
    parser = argparse.ArgumentParser(description="Seed the local department directory and fictional demonstration workspace.")
    parser.add_argument("--catalog-only", action="store_true")
    parser.add_argument("--reset-demo-password", action="store_true",
                        help="Set a new password for the demo accounts (OPD_DEMO_PASSWORD or a newly generated one)")
    args = parser.parse_args()
    settings = Settings.from_env()
    state = create_app(settings).state
    with state.session_factory() as db:
        seed_catalog(db, state.rules.emergency_department)
        if settings.demo_enabled and not args.catalog_only:
            seed_demo(db, state)
        if args.reset_demo_password:
            password_hash = PASSWORDS.hash(demo_password(new=True))
            for user in db.scalars(select(User).where(User.username.in_(DEMO_ACCOUNTS))):
                user.password_hash = password_hash
            print("Demo account password reset.")
        db.commit()
    state.engine.dispose()
    print(f"Workspace seed complete. Active database: {state.engine.dialect.name}.")


if __name__ == "__main__":
    main()
