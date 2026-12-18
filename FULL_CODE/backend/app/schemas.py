from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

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
    systolic: VitalNumber | None = None
    diastolic: VitalNumber | None = None
    heart_rate: VitalNumber | None = None
    respiratory_rate: VitalNumber | None = None
    temperature: VitalNumber | None = None
    spo2: VitalNumber | None = None
    unavailable: set[VitalKey] = Field(default_factory=set)

    @model_validator(mode="after")
    def reject_conflicting_availability(self):
        if any(getattr(self, key) is not None for key in self.unavailable):
            raise ValueError("A measurement marked unavailable cannot also have a value.")
        return self


class EarlyCheck(InputModel):
    age: Annotated[int, Field(ge=0, le=125)] | None = None
    age_months: Annotated[int, Field(ge=0, le=23)] | None = None
    pregnant: Literal["Y", "N", "unknown"] | None = None
    arrival_mode: Literal["walk-in", "brought by family", "ambulance-referred"] | None = None
    complaint: Annotated[str, StringConstraints(max_length=2000)] = ""
    language: Language = "auto"
    vitals: Vitals = Field(default_factory=Vitals)


class IntakeInput(EarlyCheck):
    age: Annotated[int, Field(ge=0, le=125)]
    gender: Gender = "unspecified"
    duration_hours: Annotated[float, Field(ge=0, le=87600, allow_inf_nan=False)] | None = None
    severity: Annotated[int, Field(ge=0, le=10)] | None = None
    history: Annotated[str, StringConstraints(max_length=2000)] = ""
    conditions: Annotated[str, StringConstraints(max_length=2000)] = ""
    medications: Annotated[str, StringConstraints(max_length=2000)] = ""
    allergies: Annotated[str, StringConstraints(max_length=2000)] = ""

    @model_validator(mode="after")
    def validate_months(self):
        if self.age_months is not None and self.age_months // 12 != self.age:
            raise ValueError("Completed years and months disagree.")
        return self


class OfficialIntake(InputModel):
    visit_id: Annotated[str, StringConstraints(min_length=1,max_length=80)]
    arrival_ts: datetime
    age_years: Annotated[int, Field(ge=0,le=125)]
    age_months: Annotated[int, Field(ge=0,le=23)] | None = None
    sex: Literal["M","F","Other"]
    pregnant: Literal["Y","N","unknown"] | None = None
    arrival_mode: Literal["walk-in","brought by family","ambulance-referred"]
    bp_systolic: VitalNumber | None = None
    bp_diastolic: VitalNumber | None = None
    pulse_bpm: VitalNumber | None = None
    temp_c: VitalNumber | None = None
    spo2_pct: VitalNumber | None = None
    chief_complaint: Annotated[str,StringConstraints(max_length=2000)] = ""
    known_conditions: Annotated[str,StringConstraints(max_length=2000)] = ""
    current_medications: Annotated[str,StringConstraints(max_length=2000)] = ""

    @model_validator(mode="before")
    @classmethod
    def csv_blanks(cls, values):
        if isinstance(values,dict):
            return {k:(None if v == "" and k in {"age_months","pregnant","bp_systolic","bp_diastolic","pulse_bpm","temp_c","spo2_pct"} else v) for k,v in values.items()}
        return values

    @model_validator(mode="after")
    def months_consistent(self):
        if self.age_months is not None and self.age_months // 12 != self.age_years:
            raise ValueError("Completed years and months disagree.")
        return self


class FieldProvenance(InputModel):
    """How a nurse verified one intake field. Values themselves are not repeated here."""
    field: Annotated[str, StringConstraints(pattern=r"^[a-z_.]{1,40}$")]
    source: Literal["manual", "voice", "ocr", "history", "device", "question"]
    status: Literal["accepted", "edited", "entered"]
    confidence: Annotated[float, Field(ge=0, le=1)] | None = None


Provenance = Annotated[list[FieldProvenance], Field(max_length=60)]


def past_date(value: date | None) -> date | None:
    if value is not None and not date(1900, 1, 1) <= value <= date.today():
        raise ValueError("Date of birth must be a past date after 1900.")
    return value


class VisitCreateInput(IntakeInput):
    request_key: UUID | None = None
    provenance: Provenance = Field(default_factory=list)


class Registration(VisitCreateInput):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    date_of_birth: date | None = None
    demo_scenario: Literal["model_unavailable", "emergency_override"] | None = None

    @model_validator(mode="after")
    def check_birth_date(self):
        past_date(self.date_of_birth)
        return self


class Reassessment(IntakeInput):
    revision: Annotated[int, Field(ge=1)]
    provenance: Provenance = Field(default_factory=list)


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
