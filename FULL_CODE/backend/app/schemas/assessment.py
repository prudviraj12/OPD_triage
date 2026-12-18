"""Assessment requests, nurse decisions and visit status changes."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from .common import InputModel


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
