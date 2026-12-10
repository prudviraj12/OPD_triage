from copy import deepcopy
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.demo.cases import CASES
from backend.app.main import create_app
from backend.app.models import AuditLog

from conftest import login


def demo(key="routine", **overrides):
    return {**deepcopy(next(case["data"] for case in CASES if case["key"] == key)), **overrides}


def register(client, key="routine", **overrides):
    response = client.post("/api/patients", json=demo(key, **overrides))
    assert response.status_code == 201, response.json()
    return response.json()


def evaluate(client, visit, **overrides):
    response = client.post(f"/api/visits/{visit['id']}/assess", json={"revision": visit["revision"], **overrides})
    assert response.status_code == 200, response.json()
    return response.json()


def review(client, visit, **values):
    assessment = visit.get("assessment")
    return client.post(f"/api/visits/{visit['id']}/decision", json={
        "revision": visit["revision"], "assessment_id": assessment["id"] if assessment else None, **values,
    })


def test_staff_authentication_authorisation_and_origin(app):
    with TestClient(app) as client:
        assert client.get("/api/queue").status_code == 401
        denied = client.post("/api/auth/login", json={"username": "demo.nurse", "password": "incorrect"})
        assert denied.status_code == 401
        assert client.post("/api/auth/login", json={"username": "demo.nurse", "password": "incorrect"},
                           headers={"origin": "https://untrusted.example"}).status_code == 403
        observer = login(client, "observer")
        assert observer.status_code == 200
        assert "HttpOnly" in observer.headers["set-cookie"]
        assert client.get("/api/queue").status_code == 200
        assert client.post("/api/patients", json=demo()).status_code == 403
        assert client.post("/api/auth/logout").status_code == 204
        assert client.get("/api/auth/me").status_code == 401


def test_registration_prediction_approval_and_consultation(client):
    pending = register(client)
    assert pending["patient_code"].startswith("OPD-")
    assert pending["intake"]["vitals"]["spo2"] == 98
    assert pending["assessment"] is None and pending["priority"] is None
    visit = evaluate(client, pending)
    assert visit["assessment"]["priority"] == 4
    assert visit["assessment"]["department"] == "Dermatology"
    assert visit["priority"] is None
    same = evaluate(client, visit)
    assert same["assessment"]["id"] == visit["assessment"]["id"]
    confirmed = review(client, visit, action="approve").json()
    assert confirmed["priority"] == 4 and confirmed["status"] == "awaiting_consultation"
    path = f"/api/visits/{visit['id']}/status"
    assert client.patch(path, json={"status": "completed"}).status_code == 409
    assert client.patch(path, json={"status": "under_consultation"}).json()["consultation_at"]
    assert client.patch(path, json={"status": "completed"}).json()["completed_at"]
    assert not client.get("/api/queue").json()["items"]
    assert client.get("/api/analytics").json()["waiting"]["visits"] == 1
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["counts"]["assessed"] == 1
    assert dashboard["activity"][0]["label"] == "Completed"


def test_invalid_measurements_and_validation_details(client):
    invalid = demo()
    invalid["vitals"]["spo2"] = 110
    response = client.post("/api/patients", json=invalid)
    assert response.status_code == 422
    assert response.json()["issues"][0]["field"] == "vitals.spo2"
    assert "110" not in response.text
    invalid["vitals"].update(spo2=99, unavailable=["spo2"])
    assert client.post("/api/patients", json=invalid).status_code == 422
    assert client.post("/api/patients", json=demo(age=22.5)).status_code == 422
    assert client.get("/api/queue").json()["total"] == 0
    assert client.get("/api/visits/999").status_code == 404


def test_registration_retry_is_idempotent(client):
    request_key = str(uuid4())
    first = register(client, "emergency", request_key=request_key)
    second = register(client, "emergency", request_key=request_key)
    assert first["id"] == second["id"]
    assert first["alerts"][0]["id"] == second["alerts"][0]["id"]
    assert client.post("/api/patients", json=demo("routine", request_key=request_key)).status_code == 409
    assert client.get("/api/queue").json()["total"] == 1


def test_conflicting_blood_pressure_routes_to_review(client):
    invalid = demo()["vitals"]
    invalid.update(systolic=114, diastolic=117)
    data = evaluate(client, register(client, vitals=invalid))
    assert data["status"] == "manual_review_required"
    assert any("readings conflict" in reason for reason in data["assessment"]["reasons"])


def test_missing_vital_abstains_and_remains_unavailable(client):
    data = evaluate(client, register(client, "missing"))
    assert data["priority"] is None
    assert data["assessment"]["status"] == "abstained"
    assert {"field": "spo2", "label": "Oxygen saturation", "state": "unavailable"} in data["assessment"]["missing"]
    assert data["intake"]["vitals"]["spo2"] is None


def test_illustrative_emergency_precedes_nlp_and_models(app, client):
    class FailingModel:
        def get(self):
            raise AssertionError("The emergency check must run without loading the model.")

    app.state.models = FailingModel()
    original = demo("emergency")
    precheck = client.post("/api/intake/emergency-check", json={
        "complaint": original["complaint"], "vitals": original["vitals"],
    }).json()
    assert precheck["emergency"]
    result = register(client, "emergency")
    assert result["status"] == "emergency_assessment_required"
    assert result["assessment"]["priority"] == 1
    assert result["assessment"]["department"] == "Emergency Medicine"
    assert {flag["id"] for flag in result["alerts"][0]["flags"]} == {
        "chest_and_breathing", "demo_low_spo2", "demo_low_systolic",
    }
    assert client.get("/api/queue?priority=1").json()["items"][0]["id"] == result["id"]
    assert client.get("/api/alerts?acknowledged=false").json()["total"] == 1


def test_alert_acknowledgement_override_and_audit(app, client):
    visit = register(client, "override")
    assert visit["assessment"]["simulated_model_priority"] == 5
    change = dict(action="override", priority=2, department="Cardiology", reason="Fictional reassessment reviewed.")
    assert review(client, visit, **change).status_code == 409
    alert_path = f"/api/alerts/{visit['alerts'][0]['id']}/acknowledge"
    alert = client.post(alert_path).json()
    assert alert["acknowledged_at"]
    assert client.post(alert_path).json()["acknowledged_at"] == alert["acknowledged_at"]
    changed = review(client, visit, **change).json()
    assert changed["assessment"]["priority"] == 1
    assert changed["priority"] == 2
    assert changed["decisions"][0]["reason"] == change["reason"]
    assert changed["status"] == "awaiting_consultation"
    with app.state.session_factory() as db:
        actions = db.scalars(select(AuditLog.action).where(AuditLog.visit_id == visit["id"])).all()
    assert actions.count("emergency_alert_acknowledged") == 1
    assert "nurse_decision_saved" in actions


def test_multilingual_original_and_nurse_confirmation(client):
    for case, expected in [("telugu", "sore_throat"), ("hindi", "abdominal_pain")]:
        visit = evaluate(client, register(client, case))
        assert visit["intake"]["complaint"] == demo(case)["complaint"]
        assert expected in [item["key"] for item in visit["assessment"]["symptoms"]]
        reviewed = evaluate(client, visit, confirmed_symptoms=[expected])
        assert reviewed["assessment"]["confirmed_symptoms"] == [expected]
        assert reviewed["assessment"]["id"] != visit["assessment"]["id"]


def test_nurse_confirmed_red_flags_trigger_a_persisted_alert(client):
    visit = evaluate(client, register(client, "ambiguous"))
    critical = evaluate(client, visit, confirmed_symptoms=["severe_breathing"])
    assert critical["assessment"]["status"] == "emergency"
    assert critical["assessment"]["confirmed_symptoms"] == ["severe_breathing"]
    assert critical["alerts"][0]["flags"][0]["id"] == "breathing_distress"


def test_negation_and_transliterated_complaints(client):
    negated = evaluate(client, register(client, complaint="I do not have chest pain."))
    assert negated["assessment"]["symptoms"][0]["state"] == "negated"
    assert not negated["alerts"]
    assert negated["assessment"]["status"] == "abstained"
    telugu = evaluate(client, register(client, complaint="Naaku chest lo noppi undi.", language="auto"))
    assert telugu["assessment"]["language"] == "te"
    assert telugu["assessment"]["symptoms"][0]["key"] == "chest_pain"


def test_abstention_for_ambiguity_language_and_unusual_age(client):
    for fields, reason in [
        ({"complaint": "I am not feeling well."}, "No positive symptom"),
        ({"complaint": "腹痛があります。", "language": "other"}, "unsupported"),
        ({"complaint": "Maybe I have a fever."}, "uncertain"),
        ({"age": 10}, "training input range"),
    ]:
        visit = evaluate(client, register(client, **fields))
        assert visit["status"] == "manual_review_required"
        assert visit["assessment"]["priority"] is None
        assert any(reason in item for item in visit["assessment"]["reasons"])


def test_unavailable_classifier_and_failed_transformers(app, client, tmp_path):
    from backend.app.services.language import ComplaintProcessor

    data = evaluate(client, register(client, "offline"))
    assert data["assessment"]["priority"] is None
    assert any("models are unavailable" in reason for reason in data["assessment"]["reasons"])
    app.state.complaints = ComplaintProcessor(tmp_path / "missing-nlp")
    data = evaluate(client, register(client))
    assert data["assessment"]["status"] == "abstained"
    assert data["assessment"]["nlp_mode"] == "fallback_after_nlp_failure"
    critical = register(client, "emergency", demo_scenario="model_unavailable")
    assert critical["assessment"]["status"] == "emergency"


def test_clinical_priority_and_arrival_queue_order(client):
    low = register(client, name="Low")
    current = evaluate(client, register(client, "ambiguous", name="Review"))
    earlier = register(client, name="Earlier urgent")
    later = register(client, name="Later urgent")
    for visit, priority in [(low, 5), (earlier, 2), (later, 2)]:
        assert review(client, visit, action="manual", priority=priority, department="General Medicine", reason="Demo review").status_code == 200
    emergency = register(client, "emergency")
    assert [item["id"] for item in client.get("/api/queue").json()["items"]] == [
        emergency["id"], earlier["id"], later["id"], current["id"], low["id"],
    ]
    assert client.get("/api/queue?q=urgent&priority=2").json()["total"] == 2
    assert client.get("/api/queue?status=manual_review_required").json()["items"][0]["id"] == current["id"]


def test_reassessment_history_and_returning_visit(client):
    visit = evaluate(client, register(client))
    approved = review(client, visit, action="approve").json()
    payload = {**approved["intake"], "complaint": "I have knee pain.", "revision": approved["revision"]}
    revised = client.post(f"/api/visits/{visit['id']}/reassess", json=payload)
    assert revised.status_code == 200
    assert revised.json()["revision"] == 2
    assert revised.json()["priority"] is None
    assert client.post(f"/api/visits/{visit['id']}/reassess", json=payload).status_code == 409
    current = evaluate(client, revised.json())
    response = client.get(f"/api/patients/{visit['patient_code']}").json()
    timeline = response["visits"][0]["reassessments"]
    assert timeline[0]["assessments"][0]["id"] == current["assessment"]["id"]
    assert timeline[1]["assessments"][0]["id"] == visit["assessment"]["id"]
    assert response["visits"][0]["decisions"][0]["assessment_id"] == visit["assessment"]["id"]
    prior = client.post(f"/api/patients/{visit['patient_code']}/visits", json=visit["intake"]).json()
    assert prior["patient_code"] == visit["patient_code"] and prior["id"] != visit["id"]


def test_database_persistence_across_app_instances(app, client):
    visit = register(client, "emergency")
    with TestClient(create_app(app.state.settings)) as reopened:
        assert login(reopened).status_code == 200
        stored = reopened.get(f"/api/visits/{visit['id']}").json()
        assert stored["alerts"][0]["id"] == visit["alerts"][0]["id"]
        assert stored["assessment"]["source"] == "emergency_rules"
