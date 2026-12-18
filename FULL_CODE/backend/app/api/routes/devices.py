"""Measurement device ingestion, synthetic simulator and nurse confirmation."""
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, StringConstraints

from backend.app.schemas import InputModel, VitalNumber
from backend.app.services.devices import measurements
from backend.app.services.devices.base import DEVICE_TYPES, RawReading
from backend.app.services.devices.simulator import SyntheticDevice
from backend.app.api.dependencies import Db, Nurse, Staff

router = APIRouter(prefix="/api/devices", tags=["Measurement devices"])
DeviceType = Literal["bp_monitor", "pulse_oximeter", "thermometer", "heart_rate_monitor"]


class MeasurementInput(InputModel):
    kind: Literal["systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2"]
    value: VitalNumber
    unit: Annotated[str, StringConstraints(max_length=8)]
    measured_at: datetime


class IngestInput(InputModel):
    device_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._:-]{3,64}$")]
    device_type: DeviceType
    measurements: Annotated[list[MeasurementInput], Field(min_length=1, max_length=6)]


class SimulateInput(InputModel):
    device_type: DeviceType


class ReviewInput(InputModel):
    action: Literal["confirm", "reject"]


@router.get("/types")
def device_types(_: Staff):
    return {"items": [{"type": key, "label": label, "kinds": list(kinds)} for key, (label, kinds) in DEVICE_TYPES.items()],
            "hardware_tested": False}


@router.post("/readings", status_code=201)
def ingest(data: IngestInput, db: Db, nurse: Nurse):
    if data.device_id.upper().startswith("SIM-"):
        raise HTTPException(422, "Device IDs starting with SIM- are reserved for the synthetic simulator.")
    rows = measurements.ingest(db, data.device_id, data.device_type,
                               [RawReading(m.kind, m.value, m.unit, m.measured_at) for m in data.measurements],
                               nurse.id, synthetic=False)
    db.commit()
    return {"items": [measurements.reading_data(row) for row in rows]}


@router.post("/simulate", status_code=201)
def simulate(data: SimulateInput, request: Request, db: Db, nurse: Nurse):
    if not request.app.state.settings.demo_enabled:
        raise HTTPException(403, "The synthetic device simulator is disabled.")
    device = SyntheticDevice(data.device_type)
    rows = measurements.ingest(db, device.device_id, device.device_type, device.read(), nurse.id, synthetic=True)
    db.commit()
    return {"items": [measurements.reading_data(row) for row in rows]}


@router.get("/readings")
def pending_readings(db: Db, _: Staff):
    return {"items": measurements.pending(db)}


@router.post("/readings/{reading_id}/review")
def review(reading_id: int, data: ReviewInput, db: Db, nurse: Nurse):
    return measurements.review(db, reading_id, data.action, nurse.id)
