"""Emergency quick registration: no form, no identity, no AI; de-duplicated; never a triage decision."""
import threading
import time
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.models import AuditLog, EmergencyRequest, Patient
from backend.app.routes import emergency as emergency_routes

INTAKE = {"age": 50, "gender": "unspecified", "language": "en", "complaint": "Found collapsed, not responding."}


def patient_help(app, **body):
    browser = TestClient(app)
    browser.post("/api/check-in/session")
    return browser, browser.post("/api/check-in/emergency", json=body)


def test_unconscious_unknown_patient_without_registration(app, client):
    started = time.perf_counter()
    response = client.post("/api/emergency/requests", json={"conditions": ["unconscious", "unknown_identity", "no_documents", "alone"]})
    assert response.status_code == 201
    item = response.json()["request"]
    assert item["reference"].startswith("EMR-") and item["created_at"] and item["visit"] is None
    feed = client.get("/api/emergency/requests").json()
    assert feed["unacknowledged"] == 1 and feed["items"][0]["reference"] == item["reference"]
    assert (time.perf_counter() - started) < 2.0
    # The request is not a triage decision: no visit, no priority, nothing in the queue yet.
    assert client.get("/api/queue").json()["total"] == 0


def test_patient_portal_request_needs_no_form_and_is_deduplicated(app, client):
    browser, first = patient_help(app, conditions=["severe_pain"])
    assert first.status_code == 201
    status = first.json()["request"]
    assert set(status) == {"reference", "created_at", "staff_notified", "staff_notified_at", "acknowledged", "resolved"}
    assert status["staff_notified"] is False  # not claimed until a nurse client has fetched it
    again = browser.post("/api/check-in/emergency", json={"conditions": ["unable_to_speak"]})
    assert again.status_code == 200 and again.json()["created"] is False
    assert again.json()["request"]["reference"] == status["reference"]
    feed = client.get("/api/emergency/requests").json()
    assert len(feed["items"]) == 1
    assert feed["items"][0]["repeat_count"] == 1
    assert {c["id"] for c in feed["items"][0]["conditions"]} == {"severe_pain", "unable_to_speak"}
    mine = browser.get("/api/check-in/emergency").json()["request"]
    assert mine["staff_notified"] is True and mine["acknowledged"] is False
    # Another browser cannot read this patient's request.
    other = TestClient(app)
    assert other.get("/api/check-in/emergency").json() == {"request": None}


def test_patient_request_requires_session_cookie(app):
    with TestClient(app) as browser:
        response = browser.post("/api/check-in/emergency", json={})
        assert response.status_code == 401
        assert "staff" in response.json()["message"]


def test_observer_does_not_mark_delivery_and_cannot_create(app, client):
    from tests.conftest import login
    browser, _ = patient_help(app)
    with TestClient(app) as observer:
        assert login(observer, "observer").status_code == 200
        assert observer.post("/api/emergency/requests", json={}).status_code == 403
        assert observer.get("/api/emergency/requests").json()["items"][0]["first_seen_at"] is None
    assert browser.get("/api/check-in/emergency").json()["request"]["staff_notified"] is False


def test_nurse_retry_with_same_request_key_creates_one_record(app, client):
    key = str(uuid4())
    one = client.post("/api/emergency/requests", json={"request_key": key})
    two = client.post("/api/emergency/requests", json={"request_key": key})
    assert one.status_code == 201 and two.status_code == 200
    assert one.json()["request"]["reference"] == two.json()["request"]["reference"]
    with app.state.session_factory() as db:
        assert db.query(EmergencyRequest).count() == 1


def test_concurrent_patient_presses_create_single_request(app, client):
    browser = TestClient(app)
    browser.post("/api/check-in/session")
    results = []

    def press():
        results.append(browser.post("/api/check-in/emergency", json={}).status_code)

    threads = [threading.Thread(target=press) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(set(results)) <= [200, 201]
    with app.state.session_factory() as db:
        assert db.query(EmergencyRequest).count() == 1


def test_portal_rate_limit(app, client, monkeypatch):
    monkeypatch.setattr(emergency_routes, "PORTAL_LIMIT", emergency_routes.quick.RateLimiter(2, 600))
    codes = []
    for _ in range(3):
        _, response = patient_help(app)
        codes.append(response.status_code)
    assert codes == [201, 201, 429]


def test_acknowledge_then_complete_unidentified_registration(app, client):
    reference = client.post("/api/emergency/requests", json={"conditions": ["unconscious"]}).json()["request"]["reference"]
    acknowledged = client.post(f"/api/emergency/requests/{reference}/acknowledge").json()
    assert acknowledged["acknowledged_at"] and acknowledged["acknowledged_by"] == "Demo Nurse"
    key = str(uuid4())
    response = client.post(f"/api/emergency/requests/{reference}/register", json={**INTAKE, "request_key": key,
        "provenance": [{"field": "age", "source": "manual", "status": "entered"}]})
    assert response.status_code == 201
    visit = response.json()
    assert visit["identity_status"] == "unidentified" and visit["name"] == f"Unidentified {reference}"
    # Normal safety rules ran on the completed intake: "not responding" is a primer red flag.
    assert visit["status"] == "emergency_assessment_required"
    created = client.get("/api/emergency/requests?include_resolved=true").json()["items"][0]
    assert created["resolution"] == "registered" and created["visit"]["id"] == visit["id"]
    assert visit["arrival"] == created["created_at"]
    # Double submission returns the same visit instead of a duplicate.
    again = client.post(f"/api/emergency/requests/{reference}/register", json={**INTAKE, "request_key": key})
    assert again.json()["id"] == visit["id"] and again.json()["already_registered"] is True
    with app.state.session_factory() as db:
        logged = [row.action for row in db.query(AuditLog)]
        assert "intake_sources_recorded" in logged and "emergency_request_registered" in logged


def test_reconcile_unidentified_patient_requires_verification(app, client):
    known = client.post("/api/patients", json={**INTAKE, "name": "Fictional Known", "complaint": "Mild rash.",
                                                "date_of_birth": "1975-04-02"}).json()
    reference = client.post("/api/emergency/requests", json={}).json()["request"]["reference"]
    visit = client.post(f"/api/emergency/requests/{reference}/register", json=INTAKE).json()
    code = known["patient_code"]
    denied = client.post(f"/api/emergency/requests/{reference}/reconcile", json={"patient_code": code, "verification": "forged"})
    assert denied.status_code == 403
    wrong = client.post(f"/api/patients/{code}/verify", json={"date_of_birth": "1975-04-03", "method": "family"})
    assert wrong.status_code == 403
    token = client.post(f"/api/patients/{code}/verify", json={"date_of_birth": "1975-04-02", "method": "family"}).json()["verification"]
    merged = client.post(f"/api/emergency/requests/{reference}/reconcile", json={"patient_code": code, "verification": token})
    assert merged.status_code == 200 and merged.json()["patient_code"] == code and merged.json()["id"] == visit["id"]
    with app.state.session_factory() as db:
        provisional = db.query(Patient).filter(Patient.name == f"Unidentified {reference}").one()
        assert provisional.identity_status == "merged"
    assert all(p["code"] != provisional.code for p in client.get("/api/patients").json()["items"])


def test_patient_checkin_after_help_request_links_visit(app, client):
    browser, response = patient_help(app)
    reference = response.json()["request"]["reference"]
    assert browser.post("/api/check-in", json={"name": "Fictional Arrival", "age": 30, "complaint": "Headache."}).status_code == 201
    item = client.get("/api/emergency/requests").json()["items"][0]
    assert item["reference"] == reference and item["visit"] is not None
    assert client.post(f"/api/emergency/requests/{reference}/resolve", json={"resolution": "linked_visit"}).status_code == 200
    assert client.get("/api/emergency/requests").json()["items"] == []
