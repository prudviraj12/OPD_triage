from ml.safety.escalation_rules import rules
from ml.safety.vital_validation import clean


def official_row(data):
    v = data.vitals
    return dict(
        age_years=data.age,
        age_months=data.age_months,
        pregnant=data.pregnant,
        arrival_mode=data.arrival_mode,
        sex={"female": "F", "male": "M", "other": "Other", "nonbinary": "Other"}.get(
            getattr(data, "gender", "")
        ),
        chief_complaint=data.complaint,
        known_conditions=getattr(data, "conditions", ""),
        current_medications=getattr(data, "medications", ""),
        bp_systolic=v.systolic,
        bp_diastolic=v.diastolic,
        pulse_bpm=v.heart_rate,
        temp_c=v.temperature,
        spo2_pct=v.spo2,
    )


class SafetyRules:
    version = "H1-primer-2026"
    emergency_department = "Emergency/Casualty"

    @classmethod
    def load(cls, path=None):
        return cls()

    def check(self, intake, confirmed=()):
        row = official_row(intake)
        evidence = [e for e in rules(row, clean(row)) if e["level"] <= 2]
        if "severe_breathing" in confirmed and not any(
            e["id"] == "RF_RESP_DISTRESS" for e in evidence
        ):
            evidence.append(
                dict(
                    id="RF_RESP_DISTRESS",
                    message="Nurse confirmed severe respiratory distress",
                    level=1
                    if intake.vitals.spo2 is not None and 50 <= intake.vitals.spo2 < 90
                    else 2,
                )
            )
        return evidence
