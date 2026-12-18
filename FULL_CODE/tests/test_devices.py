"""Measurement device ingestion and the synthetic simulator (no real hardware is tested)."""
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


def now(minutes=0):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def test_simulator_readings_are_labelled_synthetic_and_need_confirmation(app, client):
    body = client.post("/api/devices/simulate", json={"device_type": "bp_monitor"}).json()
    assert {r["kind"] for r in body["items"]} == {"systolic", "diastolic", "heart_rate"}
    assert all(r["synthetic"] and r["device_id"].startswith("SIM-") and r["status"] == "pending" for r in body["items"])
    pending = client.get("/api/devices/readings").json()["items"]
    assert len(pending) == 3
    confirmed = client.post(f"/api/devices/readings/{pending[0]['id']}/review", json={"action": "confirm"}).json()
    assert confirmed["status"] == "confirmed"
    assert client.post(f"/api/devices/readings/{pending[0]['id']}/review", json={"action": "confirm"}).status_code == 409
    assert len(client.get("/api/devices/readings").json()["items"]) == 2
    assert client.get("/api/devices/types").json()["hardware_tested"] is False


def test_ingestion_normalises_units_and_validates(app, client):
    ok = client.post("/api/devices/readings", json={"device_id": "THERMO-7", "device_type": "thermometer",
                     "measurements": [{"kind": "temperature", "value": 101.3, "unit": "°F", "measured_at": now()}]})
    reading = ok.json()["items"][0]
    assert reading["value"] == 38.5 and reading["unit"] == "°C" and reading["raw_unit"] == "°F" and not reading["synthetic"]
    impossible = client.post("/api/devices/readings", json={"device_id": "OXI-1", "device_type": "pulse_oximeter",
                             "measurements": [{"kind": "spo2", "value": 140, "unit": "%", "measured_at": now()}]})
    assert impossible.status_code == 422
    wrong_kind = client.post("/api/devices/readings", json={"device_id": "THERMO-7", "device_type": "thermometer",
                             "measurements": [{"kind": "spo2", "value": 97, "unit": "%", "measured_at": now()}]})
    assert wrong_kind.status_code == 422
    future = client.post("/api/devices/readings", json={"device_id": "OXI-1", "device_type": "pulse_oximeter",
                         "measurements": [{"kind": "spo2", "value": 97, "unit": "%", "measured_at": now(30)}]})
    assert future.status_code == 422
    reserved = client.post("/api/devices/readings", json={"device_id": "SIM-FAKE", "device_type": "thermometer",
                           "measurements": [{"kind": "temperature", "value": 37, "unit": "°C", "measured_at": now()}]})
    assert reserved.status_code == 422


def test_stale_reading_cannot_be_confirmed(app, client):
    body = client.post("/api/devices/readings", json={"device_id": "BP-3", "device_type": "heart_rate_monitor",
                       "measurements": [{"kind": "heart_rate", "value": 80, "unit": "bpm", "measured_at": now(-15)}]}).json()
    reading = body["items"][0]
    assert reading["fresh"] is False
    assert client.post(f"/api/devices/readings/{reading['id']}/review", json={"action": "confirm"}).status_code == 409


def test_device_roles(app):
    from tests.conftest import login
    with TestClient(app) as observer:
        login(observer, "observer")
        assert observer.post("/api/devices/simulate", json={"device_type": "thermometer"}).status_code == 403
        assert observer.get("/api/devices/readings").status_code == 200
    with TestClient(app) as anonymous:
        assert anonymous.get("/api/devices/readings").status_code == 401
