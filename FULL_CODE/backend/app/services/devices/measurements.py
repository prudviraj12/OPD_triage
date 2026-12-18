"""Standard measurement ingestion: unit normalisation, validation and nurse confirmation."""
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import DeviceReading, utc_stamp, utcnow
from backend.app.services.patients.visits import audit
from .base import DEVICE_TYPES, RawReading

CANONICAL = {"systolic": "mmHg", "diastolic": "mmHg", "heart_rate": "bpm", "respiratory_rate": "/min",
             "temperature": "°C", "spo2": "%"}
CONVERSIONS = {
    ("systolic", "kPa"): lambda v: v * 7.50062, ("diastolic", "kPa"): lambda v: v * 7.50062,
    ("temperature", "°F"): lambda v: (v - 32) * 5 / 9, ("temperature", "F"): lambda v: (v - 32) * 5 / 9,
    ("temperature", "C"): lambda v: v, ("heart_rate", "/min"): lambda v: v,
}
# Physically possible values (outside → rejected as a device/transmission error). Clinical
# interpretation stays with the existing safety engine after the nurse confirms a reading.
POSSIBLE = {"systolic": (30, 300), "diastolic": (10, 200), "heart_rate": (10, 300), "respiratory_rate": (2, 90),
            "temperature": (25, 46), "spo2": (30, 100)}
FRESH_MINUTES = 10


def normalise(kind: str, value: float, unit: str) -> tuple[float, str]:
    if kind not in CANONICAL:
        raise HTTPException(422, f"Unsupported measurement: {kind}.")
    if unit == CANONICAL[kind]:
        converted = value
    elif (kind, unit) in CONVERSIONS:
        converted = CONVERSIONS[(kind, unit)](value)
    else:
        raise HTTPException(422, f"Unsupported unit {unit} for {kind}.")
    low, high = POSSIBLE[kind]
    if not low <= converted <= high:
        raise HTTPException(422, f"{kind} value {value:g} {unit} is not physically possible. Re-measure.")
    return round(converted, 1), CANONICAL[kind]


def ingest(db: Session, device_id: str, device_type: str, readings: list[RawReading], submitted_by: int,
           synthetic: bool) -> list[DeviceReading]:
    if device_type not in DEVICE_TYPES:
        raise HTTPException(422, "Unknown device type.")
    allowed = DEVICE_TYPES[device_type][1]
    now = utcnow()
    stored = []
    for reading in readings:
        if reading.kind not in allowed:
            raise HTTPException(422, f"A {DEVICE_TYPES[device_type][0].lower()} cannot report {reading.kind}.")
        measured = reading.measured_at.replace(tzinfo=None)
        if measured > now + timedelta(minutes=2) or measured < now - timedelta(hours=24):
            raise HTTPException(422, "The measurement time is outside the accepted window. Check the device clock.")
        value, unit = normalise(reading.kind, reading.value, reading.unit)
        row = DeviceReading(device_id=device_id, device_type=device_type, kind=reading.kind, value=value, unit=unit,
                            raw_value=reading.value, raw_unit=reading.unit, measured_at=measured,
                            synthetic=synthetic, submitted_by=submitted_by)
        db.add(row)
        stored.append(row)
    db.flush()
    audit(db, submitted_by, "device_readings_received", None, device_id=device_id, count=len(stored), synthetic=synthetic)
    return stored


def reading_data(row: DeviceReading) -> dict:
    age = (utcnow() - row.measured_at).total_seconds()
    return {"id": row.id, "device_id": row.device_id, "device_type": row.device_type,
            "device_label": DEVICE_TYPES[row.device_type][0], "kind": row.kind, "value": row.value, "unit": row.unit,
            "raw_value": row.raw_value, "raw_unit": row.raw_unit, "measured_at": utc_stamp(row.measured_at),
            "age_seconds": int(age), "fresh": age <= FRESH_MINUTES * 60, "synthetic": row.synthetic,
            "status": row.status}


def pending(db: Session) -> list[dict]:
    since = utcnow() - timedelta(minutes=FRESH_MINUTES * 3)
    rows = db.scalars(select(DeviceReading).where(DeviceReading.status == "pending", DeviceReading.received_at >= since)
                      .order_by(DeviceReading.measured_at.desc()).limit(50))
    return [reading_data(row) for row in rows]


def review(db: Session, reading_id: int, action: str, nurse_id: int) -> dict:
    row = db.get(DeviceReading, reading_id)
    if row is None:
        raise HTTPException(404, "Reading not found.")
    if row.status != "pending":
        raise HTTPException(409, "This reading was already reviewed.")
    if action == "confirm" and (utcnow() - row.measured_at).total_seconds() > FRESH_MINUTES * 60:
        raise HTTPException(409, f"This reading is older than {FRESH_MINUTES} minutes. Measure again.")
    row.status = "confirmed" if action == "confirm" else "rejected"
    row.reviewed_by, row.reviewed_at = nurse_id, utcnow()
    audit(db, nurse_id, "device_reading_" + row.status, None, reading_id=row.id, kind=row.kind, synthetic=row.synthetic)
    db.commit()
    return reading_data(row)
