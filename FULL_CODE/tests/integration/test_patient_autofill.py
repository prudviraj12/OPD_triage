"""Returning-patient smart registration: verification gate, historical vs current separation."""
from fastapi.testclient import TestClient

BASE = {"age": 52, "gender": "male", "language": "en", "complaint": "Fever and cough.",
        "conditions": "Hypertension", "medications": "Amlodipine 5 mg", "allergies": "Penicillin",
        "vitals": {"systolic": 150, "diastolic": 95, "spo2": 97}}


def registered(client, **extra):
    return client.post("/api/patients", json={**BASE, "name": "Fictional Returning", **extra}).json()["patient_code"]


def verify(client, code, **body):
    return client.post(f"/api/patients/{code}/verify", json={"method": "id_card", **body})


def test_summary_requires_verification(app, client):
    code = registered(client, date_of_birth="1972-06-15")
    assert client.post(f"/api/patients/{code}/summary", json={"verification": "forged"}).status_code == 403
    assert verify(client, code, date_of_birth="1972-06-16").status_code == 403
    assert verify(client, code, name="Fictional Returning").status_code == 403  # DOB required when recorded
    ok = verify(client, code, date_of_birth="1972-06-15").json()
    assert ok["basis"] == "date_of_birth"
    summary = client.post(f"/api/patients/{code}/summary", json={"verification": ok["verification"]}).json()
    assert summary["history"]["conditions"][0]["value"] == "Hypertension"
    assert summary["history"]["allergies"][0]["value"] == "Penicillin"
    assert summary["demographics"]["age_basis"] == "date_of_birth" and summary["demographics"]["age"] >= 54


def test_previous_vitals_symptoms_priorities_never_returned(app, client):
    code = registered(client, date_of_birth="1972-06-15")
    token = verify(client, code, date_of_birth="1972-06-15").json()["verification"]
    summary = client.post(f"/api/patients/{code}/summary", json={"verification": token}).json()
    flat = str(summary)
    assert "150" not in flat and "Fever" not in flat and "priority" not in flat
    assert summary["excluded"] == ["vital signs", "symptoms", "triage priorities"]


def test_name_only_fallback_for_records_without_birth_date(app, client):
    code = registered(client)
    assert verify(client, code, name="someone else").status_code == 403
    ok = verify(client, code, name="  fictional   RETURNING ").json()
    assert ok["basis"] == "name_only"
    update = client.patch(f"/api/patients/{code}/demographics",
                          json={"verification": ok["verification"], "date_of_birth": "1972-06-15"})
    assert update.status_code == 200
    assert verify(client, code, name="Fictional Returning").status_code == 403  # DOB now required


def test_verification_bound_to_patient_and_nurse(app, client):
    first = registered(client, date_of_birth="1980-01-01")
    second = registered(client, date_of_birth="1990-01-01")
    token = verify(client, first, date_of_birth="1980-01-01").json()["verification"]
    assert client.post(f"/api/patients/{second}/summary", json={"verification": token}).status_code == 403


def test_unauthorised_roles_cannot_read_records(app, client):
    from tests.conftest import login
    code = registered(client, date_of_birth="1980-01-01")
    with TestClient(app) as anonymous:
        assert verify(anonymous, code, date_of_birth="1980-01-01").status_code == 401
        assert anonymous.get(f"/api/patients/{code}").status_code == 401
    with TestClient(app) as observer:
        login(observer, "observer")
        assert verify(observer, code, date_of_birth="1980-01-01").status_code == 403
    with TestClient(app) as patient:
        patient.post("/api/check-in/session")
        assert patient.get(f"/api/patients/{code}").status_code == 401


def test_history_applies_through_conflict_resolver(app, client):
    body = client.post("/api/intake/extract", json={
        "structured": [{"field": "conditions", "value": "Hypertension", "source": "history"},
                       {"field": "allergies", "value": "Penicillin", "source": "history"}],
        "current": {"allergies": "Sulfa"}, "verified": ["allergies"]}).json()
    rows = {row["field"]: row for row in body["fields"]}
    assert rows["conditions"]["status"] == "new" and rows["conditions"]["needs_review"]
    assert rows["allergies"]["status"] == "conflict" and rows["allergies"]["current"] == "Sulfa"


def test_returning_visit_duplicate_submission(app, client):
    from uuid import uuid4
    code = registered(client)
    key = str(uuid4())
    payload = {**BASE, "request_key": key}
    one = client.post(f"/api/patients/{code}/visits", json=payload).json()
    two = client.post(f"/api/patients/{code}/visits", json=payload).json()
    assert one["id"] == two["id"]
