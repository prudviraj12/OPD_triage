from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

VitalKey = Literal["systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2"]
Language = Literal["auto", "en", "te", "hi", "other"]
VitalNumber = Annotated[float, Field(allow_inf_nan=False)]
Gender = Literal["female", "male", "nonbinary", "other", "unspecified"]

VITAL_LABELS = {
    "systolic": "Systolic blood pressure",
    "diastolic": "Diastolic blood pressure",
    "heart_rate": "Heart rate",
    "respiratory_rate": "Respiratory rate",
    "temperature": "Temperature",
    "spo2": "Oxygen saturation",
}


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Vitals(InputModel):
    systolic: Annotated[VitalNumber, Field(ge=0, le=350)] | None = None
    diastolic: Annotated[VitalNumber, Field(ge=0, le=250)] | None = None
    heart_rate: Annotated[VitalNumber, Field(ge=0, le=350)] | None = None
    respiratory_rate: Annotated[VitalNumber, Field(ge=0, le=150)] | None = None
    temperature: Annotated[VitalNumber, Field(ge=20, le=50)] | None = None
    spo2: Annotated[VitalNumber, Field(ge=0, le=100)] | None = None
    unavailable: set[VitalKey] = Field(default_factory=set)

    @model_validator(mode="after")
    def reject_conflicting_availability(self):
        if any(getattr(self, key) is not None for key in self.unavailable):
            raise ValueError("A measurement marked unavailable cannot also have a value.")
        return self


class EarlyCheck(InputModel):
    complaint: Annotated[str, StringConstraints(max_length=2000)] = ""
    language: Language = "auto"
    vitals: Vitals = Field(default_factory=Vitals)


class IntakeInput(EarlyCheck):
    age: Annotated[int, Field(ge=0, le=125)]
    gender: Gender = "unspecified"
    complaint: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    duration_hours: Annotated[float, Field(ge=0, le=87600, allow_inf_nan=False)] | None = None
    severity: Annotated[int, Field(ge=0, le=10)] | None = None
    history: Annotated[str, StringConstraints(max_length=2000)] = ""
    conditions: Annotated[str, StringConstraints(max_length=2000)] = ""
    medications: Annotated[str, StringConstraints(max_length=2000)] = ""
    allergies: Annotated[str, StringConstraints(max_length=2000)] = ""

    @field_validator("complaint")
    @classmethod
    def complaint_must_contain_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter the patient's chief complaint.")
        return value


class VisitCreateInput(IntakeInput):
    request_key: UUID | None = None


class Registration(VisitCreateInput):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    demo_scenario: Literal["model_unavailable", "emergency_override"] | None = None


class Reassessment(IntakeInput):
    revision: Annotated[int, Field(ge=1)]


class Login(InputModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class AssessRequest(InputModel):
    revision: Annotated[int, Field(ge=1)]
    confirmed_symptoms: Annotated[list[str], Field(max_length=30)] | None = None
    retry: bool = False


class DecisionInput(InputModel):
    revision: Annotated[int, Field(ge=1)]
    assessment_id: Annotated[int, Field(ge=1)] | None = None
    action: Literal["approve", "override", "manual"]
    priority: Annotated[int, Field(ge=1, le=5)] | None = None
    department: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""

    @model_validator(mode="after")
    def require_manual_decision_details(self):
        if self.action == "approve":
            if self.assessment_id is None or self.priority is not None or self.department is not None:
                raise ValueError("Select a current assessment to approve.")
        elif self.priority is None or not self.department or not self.reason:
            raise ValueError("Enter a priority, department and reason for the nurse decision.")
        return self


VisitStatus = Literal[
    "awaiting_assessment", "emergency_assessment_required", "manual_review_required",
    "awaiting_consultation", "under_consultation", "completed",
]


class StatusInput(InputModel):
    status: Literal["awaiting_consultation", "under_consultation", "completed"]
