"""Extensible interface for bedside measurement devices.

A real integration (Bluetooth LE GATT, serial/USB, HL7/FHIR gateway) implements
``DeviceAdapter.read()`` and posts the readings to ``POST /api/devices/readings``. No real
hardware has been tested with this prototype; only the synthetic simulator is provided.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

DEVICE_TYPES = {
    "bp_monitor": ("Digital blood pressure monitor", ("systolic", "diastolic", "heart_rate")),
    "pulse_oximeter": ("Pulse oximeter", ("spo2", "heart_rate")),
    "thermometer": ("Digital thermometer", ("temperature",)),
    "heart_rate_monitor": ("Heart rate monitor", ("heart_rate",)),
}


@dataclass(frozen=True, slots=True)
class RawReading:
    kind: str
    value: float
    unit: str
    measured_at: datetime


class DeviceAdapter(ABC):
    device_type: str
    synthetic: bool = False

    def __init__(self, device_id: str):
        if self.device_type not in DEVICE_TYPES:
            raise ValueError("Unknown device type.")
        self.device_id = device_id

    @abstractmethod
    def read(self) -> list[RawReading]:
        """Return the latest measurement(s) from the device."""
