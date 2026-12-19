"""Emergency quick registration: no form, no identity, no AI; de-duplicated; never a triage decision."""
import threading
import time
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.models import AuditLog, EmergencyRequest, Patient
from backend.app.api.routes import emergency as emergency_routes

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
    # Generating a response does not prove the nurse browser received it.
    assert browser.get("/api/check-in/emergency").json()["request"]["staff_notified"] is False
    path = f"/api/emergency/requests/{status['reference']}/received"
    assert browser.post(path).status_code == 401
    assert client.post(path).status_code == 204
    mine = browser.get("/api/check-in/emergency").json()["request"]
    assert client.post(path).status_code == 204
    assert browser.get("/api/check-in/emergency").json()["request"] == mine
    with app.state.session_factory() as db:
        stored = db.query(EmergencyRequest).one()
        assert len(stored.open_key) <= EmergencyRequest.open_key.type.length
        assert stored.open_key == stored.requester_key
    assert mine["staff_notified"] is True and mine["acknowledged"] is False
    # Another browser cannot read this patient's request.
    other = TestClient(app)
    assert other.get("/api/check-in/emergency").json() == {"request": None}


def test_receipt_only_confirms_the_returned_reference(app, client, monkeypatch):
    monkeypatch.setattr(emergency_routes, "PORTAL_LIMIT", emergency_routes.quick.RateLimiter(5, 600))
    first, _ = patient_help(app)
    second, result = patient_help(app)
    reference = result.json()["request"]["reference"]
    # Two requests can share a clock tick. The newest ID must win the tie.
    with app.state.session_factory.begin() as db:
        older, newer = db.query(EmergencyRequest).order_by(EmergencyRequest.id).all()
        newer.created_at = older.created_at
    feed = client.get("/api/emergency/requests?limit=1").json()
    assert [row["reference"] for row in feed["items"]] == [reference]
    assert client.post(f"/api/emergency/requests/{reference}/received").status_code == 204
    assert second.get("/api/check-in/emergency").json()["request"]["staff_notified"]
    assert not first.get("/api/check-in/emergency").json()["request"]["staff_notified"]


def test_legacy_open_key_reused(app, monkeypatch):
    monkeypatch.setattr(emergency_routes, "PORTAL_LIMIT", emergency_routes.quick.RateLimiter(5, 600))
    browser, response = patient_help(app)
    with app.state.session_factory.begin() as db:
        item = db.query(EmergencyRequest).one()
        item.open_key = "patient:" + item.requester_key
    again = browser.post("/api/check-in/emergency", json={})
    assert again.status_code == 200
    assert again.json()["request"]["reference"] == response.json()["request"]["reference"]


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
        item = observer.get("/api/emergency/requests").json()["items"][0]
        assert item["first_seen_at"] is None
        assert observer.post(f"/api/emergency/requests/{item['reference']}/received").status_code == 403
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

def test_only_configured_tunnel_accepts_patient_posts(monkeypatch, app):
    from dataclasses import replace
    from backend.app.core.config import Settings
    from backend.app.main import create_app

    origin = "https://fictional-5173.inc1.devtunnels.ms"
    other = "https://other-5173.inc1.devtunnels.ms"
    monkeypatch.setenv("OPD_TUNNEL_ORIGIN", origin + "/")
    configured = Settings.from_env()
    assert origin in configured.origins and other not in configured.origins
    assert configured.secure_cookie
    settings = replace(app.state.settings, origins=configured.origins, secure_cookie=configured.secure_cookie)
    proxy = create_app(settings)
    with TestClient(proxy, base_url=origin) as browser:
        path = "/api/check-in/session"
        assert browser.post(path, headers={"Origin": other}).status_code == 403
        assert not browser.cookies
        preflight = browser.options(path, headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        assert preflight.headers["access-control-allow-origin"] == origin
        response = browser.post(path, headers={"Origin": origin})
        assert response.status_code == 204
        cookie = response.headers["set-cookie"].lower()
        for item in ("secure", "httponly", "samesite=strict", "path=/api/check-in"):
            assert item in cookie
        assert browser.post("/api/check-in/emergency", json={}, headers={"Origin": other}).status_code == 403
        assert browser.post("/api/check-in/emergency", json={"conditions": ["invalid"]},
                            headers={"Origin": origin}).status_code == 422
        assert browser.post("/api/emergency/requests", json={}, headers={"Origin": origin}).status_code == 401
