"""Shared request types and validation helpers."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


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


def past_date(value: date | None) -> date | None:
    if value is not None and not date(1900, 1, 1) <= value <= date.today():
        raise ValueError("Date of birth must be a past date after 1900.")
    return value
