import json
from pathlib import Path

DEPARTMENTS = ('Emergency/Casualty', 'General Medicine', 'Paediatrics', 'Obstetrics & Gynaecology', 'General Surgery', 'Orthopaedics', 'ENT', 'Ophthalmology', 'Dermatology', 'Psychiatry', 'Dental', 'Cardiology', 'Pulmonology/Chest & TB')
STATUSES = {
    "awaiting_assessment": "Awaiting assessment",
    "emergency_assessment_required": "Emergency assessment required",
    "manual_review_required": "Manual review required",
    "awaiting_consultation": "Awaiting consultation",
    "under_consultation": "Under consultation",
    "completed": "Completed",
}
WAITING = tuple(list(STATUSES)[:4])
TARGETS = {
    "emergency_recall": 0.95, "triage_accuracy": 0.85,
    "department_accuracy": 0.85, "response_ms": 3000,
}
DEMO_NOTICE = (
    "Research and hackathon prototype. Not clinically validated. "
    "All recommendations require assessment by qualified medical staff."
)


def level_labels() -> dict:
    from os import getenv

    path = Path(getenv("OPD_LABELS_PATH") or Path(__file__).with_name("triage_labels.json"))
    with path.open(encoding="utf-8") as source:
        labels = json.load(source)
    if set(labels) != {"1", "2", "3", "4", "5"} or any(
        not isinstance(label, str) or not label.strip() for label in labels.values()
    ):
        raise ValueError("Provide a display label for each of the five triage levels.")
    return labels
