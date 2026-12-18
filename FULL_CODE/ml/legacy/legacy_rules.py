import json
from collections.abc import Collection
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from backend.app.schemas import EarlyCheck, VitalKey
from backend.app.services.assessments.language import LEXICON, lexicon_extract


class Rule(BaseModel):
    id: str
    message: str
    all_symptoms: list[str] = Field(default_factory=list)
    vital: VitalKey | None = None
    lte: float | None = None
    gte: float | None = None
    unit: str = ""

    @model_validator(mode="after")
    def validate_trigger(self):
        if self.all_symptoms:
            if self.vital or self.lte is not None or self.gte is not None or set(self.all_symptoms) - set(LEXICON):
                raise ValueError("Symptom rules require recognised symptom keys.")
        elif self.vital is None or (self.lte is None) == (self.gte is None):
            raise ValueError("Vital rules require a measurement and exactly one lower or upper bound.")
        return self


class SafetyRules(BaseModel):
    version: str
    scope: str
    emergency_level: Literal[1]
    emergency_department: str
    rules: list[Rule]

    @classmethod
    def load(cls, path: Path) -> "SafetyRules":
        with path.open(encoding="utf-8") as source:
            return cls.model_validate(json.load(source))

    def check(self, intake: EarlyCheck, confirmed: Collection[str] = ()) -> list[dict]:
        symptoms = lexicon_extract(intake.complaint, intake.language).positive | set(confirmed)
        flags = []
        for rule in self.rules:
            if rule.all_symptoms and set(rule.all_symptoms) <= symptoms:
                flags.append({"id": rule.id, "message": rule.message})
            if rule.vital:
                value = getattr(intake.vitals, rule.vital)
                below = value is not None and rule.lte is not None and value <= rule.lte
                above = value is not None and rule.gte is not None and value >= rule.gte
                if below or above:
                    reading = f"{value:g}{rule.unit}" if rule.unit == "%" else f"{value:g} {rule.unit}".strip()
                    flags.append({"id": rule.id, "message": rule.message, "reading": reading})
        return flags
