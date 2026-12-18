"""ORM models, one module per domain. Importing this package registers every table on
``Base.metadata`` (Alembic relies on that), and ``backend.app.models`` keeps exporting every model.

Table names, columns, keys and indexes are unchanged; see docs/database/DATABASE_ARCHITECTURE.md.
"""

from .assessment import Assessment, NurseDecision
from .audit import AuditLog
from .department import Department
from .emergency import EmergencyAlert, EmergencyRequest
from .intake_data import DeviceReading, IntakeFieldSource
from .patient import Patient
from .timestamps import utc_stamp, utcnow
from .user import User
from .visit import Complaint, Intake, Visit, VitalSigns

__all__ = [
    "Assessment", "AuditLog", "Complaint", "Department", "DeviceReading", "EmergencyAlert", "EmergencyRequest",
    "Intake", "IntakeFieldSource", "NurseDecision", "Patient", "User", "Visit", "VitalSigns", "utc_stamp", "utcnow",
]
