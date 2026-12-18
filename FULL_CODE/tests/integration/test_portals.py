from fastapi.testclient import TestClient

from backend.app.demo.seed import DEMO_PASSWORD
from backend.app.models import User
from backend.app.core.security import PASSWORDS

FORM = {"name": "Fictional arrival", "age": 35, "language": "en", "complaint": "I have a rash."}


def test_patient_receipt_is_private_and_follows_nurse_review(app, client):
    with TestClient(app) as patient, TestClient(app) as other:
        assert patient.post("/api/check-in", json=FORM).status_code == 401
        assert patient.post("/api/check-in/session").status_code == 204
        assert patient.post("/api/check-in", json={**FORM, "priority": 1}).status_code == 422
        receipt = patient.post("/api/check-in", json=FORM).json()["visit"]
        assert set(receipt) == {"token", "status", "department"}
        assert receipt["department"] is None
        assert patient.post("/api/check-in", json=FORM).json()["visit"] == receipt
        assert other.get("/api/check-in").json() == {"visit": None}
        assert patient.get("/api/queue").status_code == 401
        queue = client.get("/api/queue").json()
        assert queue["total"] == 1
        visit_id = queue["items"][0]["id"]
        assert client.post(f"/api/visits/{visit_id}/decision", json={
            "action": "manual", "priority": 4, "department": "General Medicine", "revision": 1,
            "reason": "Reviewed fictional intake.",
        }).status_code == 200
        assert patient.get("/api/check-in").json()["visit"]["department"] == "General Medicine"
        patient.post("/api/check-in/forget")
        assert patient.get("/api/check-in").json() == {"visit": None}


def test_patient_emergency_enters_staff_workflow(app, client):
    with TestClient(app) as patient:
        patient.post("/api/check-in/session")
        response = patient.post("/api/check-in", json={**FORM, "complaint": "Chest pain and difficulty breathing."})
        assert response.status_code == 201
        assert response.json()["visit"]["status"] == "emergency_assessment_required"
        assert client.get("/api/alerts?acknowledged=false").json()["total"] == 1


def test_management_receives_aggregates_and_cannot_open_clinical_records(app):
    with app.state.session_factory.begin() as db:
        db.add(User(username="manager", display_name="Manager", role="management",
                    password_hash=PASSWORDS.hash(DEMO_PASSWORD)))
    with TestClient(app) as manager:
        assert manager.post("/api/auth/login", json={"username":"manager","password":DEMO_PASSWORD}).status_code == 200
        assert manager.get("/api/analytics").status_code == 200
        assert manager.get("/api/model-evaluation").status_code == 200
        for path in ("queue", "dashboard", "patients", "visits/1", "alerts", "patients/OPD-1"):
            assert manager.get("/api/" + path).status_code == 403
        assert manager.post("/api/patients", json=FORM).status_code == 403
