"""SYNTHETIC device simulator for demonstrations only.

Generates random readings so the confirmation workflow can be shown without hardware.
Every reading is stored with ``synthetic=True`` and labelled "Synthetic simulator" in the
UI. These numbers are not measurements of any person.
"""
import random

from ...models import utcnow
from .base import DeviceAdapter, RawReading


class SyntheticDevice(DeviceAdapter):
    synthetic = True
    RANGES = {"systolic": (100, 165), "diastolic": (60, 100), "heart_rate": (58, 118), "spo2": (90, 100),
              "temperature": (36.2, 39.4), "respiratory_rate": (12, 26)}

    def __init__(self, device_type: str, rng: random.Random | None = None):
        self.device_type = device_type
        super().__init__(f"SIM-{device_type.upper()}-01")
        self.rng = rng or random.Random()

    def read(self) -> list[RawReading]:
        from .base import DEVICE_TYPES
        now = utcnow()
        readings = []
        for kind in DEVICE_TYPES[self.device_type][1]:
            low, high = self.RANGES[kind]
            value = round(self.rng.uniform(low, high), 1) if kind == "temperature" else float(self.rng.randint(int(low), int(high)))
            readings.append(RawReading(kind, value, {"temperature": "°C", "spo2": "%", "heart_rate": "bpm"}.get(kind, "mmHg"), now))
        if self.device_type == "bp_monitor" and readings[0].value <= readings[1].value + 20:
            readings[0] = RawReading("systolic", readings[1].value + 35, "mmHg", now)
        return readings
