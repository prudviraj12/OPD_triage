from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints

from .common import InputModel
from .intake import VisitCreateInput

EmergencyCondition = Literal[
    "unable_to_speak", "unconscious", "unknown_identity", "no_documents", "alone", "severe_pain",
]
CONDITION_LABELS = {
    "unable_to_speak": "Unable to speak",
    "unconscious": "Unconscious or unresponsive",
    "unknown_identity": "Identity unknown",
    "no_documents": "No medical documents",
    "alone": "No family member present",
    "severe_pain": "Severe pain or distress",
}


class EmergencyRequestInput(InputModel):
    conditions: Annotated[list[EmergencyCondition], Field(max_length=6)] = Field(default_factory=list)
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    request_key: UUID | None = None


class EmergencyRegistration(VisitCreateInput):
    """Completes the intake for an emergency request. Either an existing verified patient,
    a name for a new patient, or neither (the patient is recorded as unidentified)."""
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ""
    patient_code: Annotated[str, StringConstraints(strip_whitespace=True, max_length=24)] | None = None
    verification: Annotated[str, StringConstraints(max_length=400)] | None = None


class EmergencyResolution(InputModel):
    resolution: Literal["linked_visit", "duplicate", "no_assistance_needed"]


class Reconciliation(InputModel):
    patient_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]
    verification: Annotated[str, StringConstraints(min_length=1, max_length=400)]
