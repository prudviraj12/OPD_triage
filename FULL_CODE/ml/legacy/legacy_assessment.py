import logging
from pathlib import Path
from threading import Lock

from ml.legacy.legacy_rules import SafetyRules
from backend.app.schemas import IntakeInput, VITAL_LABELS
from backend.app.services.assessments.language import ComplaintProcessor, LABELS, LEXICON

logger = logging.getLogger(__name__)

NUMERIC_FEATURES = [
    "age", "duration_hours", "severity", *VITAL_LABELS,
    "history_reported", "conditions_reported", "medications_reported", "allergies_reported",
    *[f"symptom_{key}" for key in LEXICON],
]


def features(intake: IntakeInput, symptoms: set[str]) -> dict:
    return {
        "age": intake.age,
        "duration_hours": intake.duration_hours,
        "severity": intake.severity,
        **{key: getattr(intake.vitals, key) for key in VITAL_LABELS},
        **{f"{key}_reported": int(bool(getattr(intake, key).strip()))
           for key in ("history", "conditions", "medications", "allergies")},
        **{f"symptom_{key}": int(key in symptoms) for key in LEXICON},
    }


class ModelStore:
    def __init__(self, path: Path):
        self.path = path
        self.cached_stamp = None
        self.cached_bundle = None
        self.lock = Lock()

    def get(self):
        artifact = self.path / "models.joblib"
        with self.lock:
            try:
                stamp = artifact.stat().st_mtime_ns
            except OSError:
                return None
            if self.cached_stamp != stamp:
                try:
                    import joblib

                    bundle = joblib.load(artifact)
                    required = {
                        "triage", "department", "triage_labels", "department_labels",
                        "feature_names", "thresholds", "ranges", "source",
                    }
                    if not required <= bundle.keys() or bundle["feature_names"] != NUMERIC_FEATURES:
                        raise ValueError("The model requires a different feature schema.")
                    self.cached_bundle = bundle
                except Exception:
                    logger.warning("The locally configured model artifact could not be loaded.")
                    self.cached_bundle = None
                self.cached_stamp = stamp
            return self.cached_bundle


def predict(bundle: dict, row: dict) -> dict:
    import pandas as pd

    frame = pd.DataFrame([row], columns=NUMERIC_FEATURES, dtype=float)
    output = {}
    for target in ("triage", "department"):
        probabilities = bundle[target].predict_proba(frame)[0]
        top = int(probabilities.argmax())
        output[target] = bundle[f"{target}_labels"][top]
        output[f"{target}_score"] = float(probabilities[top])
    return output


def assess(
    intake: IntakeInput,
    rules: SafetyRules,
    processor: ComplaintProcessor,
    store: ModelStore,
    flags: list[dict],
    confirmed: list[str] | None = None,
    scenario: str | None = None,
) -> dict:
    missing = [
        {"field": key, "label": label, "state": "unavailable" if key in intake.vitals.unavailable else "missing"}
        for key, label in VITAL_LABELS.items() if getattr(intake.vitals, key) is None
    ]
    if intake.duration_hours is None:
        missing.append({"field": "duration_hours", "label": "Symptom duration", "state": "missing"})
    if intake.severity is None:
        missing.append({"field": "severity", "label": "Symptom severity", "state": "missing"})

    result = {
        "status": "abstained", "priority": None, "department": None,
        "source": "manual_review", "missing": missing, "flags": flags, "reasons": [],
        "symptoms": [], "confirmed_symptoms": confirmed, "language": intake.language,
        "nlp_mode": "demo_lexicon", "features": [], "scores": None,
    }
    # Safety decisions never wait for transformer inference or classifier loading.
    if flags:
        from backend.app.services.assessments.language import lexicon_extract

        extraction = lexicon_extract(intake.complaint, intake.language)
        reasons = ["The independent emergency rules flagged this visit for immediate nurse assessment."]
        if scenario == "emergency_override":
            reasons.append("The simulated Level 5 model output was superseded by the emergency rules.")
        return {
            **result, "status": "emergency", "priority": rules.emergency_level,
            "department": rules.emergency_department, "source": "emergency_rules",
            "language": extraction.language, "symptoms": [item.as_dict() for item in extraction.symptoms],
            "reasons": reasons, "simulated_model_priority": 5 if scenario == "emergency_override" else None,
        }

    extraction = processor.extract(intake.complaint, intake.language)
    symptoms = set(confirmed) if confirmed is not None else extraction.positive
    reasons = []
    if missing:
        reasons.append("The demonstration models require all six vital signs, symptom duration and severity.")
    if extraction.language == "other":
        reasons.append("The complaint language is unsupported.")
    if not symptoms:
        reasons.append("No positive symptom could be reliably identified.")
    if confirmed is None and any(item.state == "uncertain" for item in extraction.symptoms):
        reasons.append("One or more symptoms are uncertain. Ask the patient and confirm the symptom checklist.")
    if extraction.failed:
        reasons.append("Local transformer processing failed. The demonstration matcher is shown for review.")
    systolic, diastolic = intake.vitals.systolic, intake.vitals.diastolic
    if systolic is not None and diastolic is not None and systolic <= diastolic:
        reasons.append("The blood pressure readings conflict. Recheck systolic and diastolic values.")
    result.update(
        reasons=reasons,
        symptoms=[item.as_dict() for item in extraction.symptoms],
        language=extraction.language,
        nlp_mode=extraction.mode,
        features=[LABELS[key] for key in LEXICON if key in symptoms],
    )
    bundle = None if scenario == "model_unavailable" else store.get()
    if bundle is None:
        reasons.append("The triage and department models are unavailable.")
    if reasons:
        return result

    row = features(intake, symptoms)
    outside = [
        VITAL_LABELS.get(key, key.replace("_", " ").capitalize())
        for key, (low, high) in bundle["ranges"].items()
        if row[key] is not None and not low <= row[key] <= high
    ]
    if outside:
        reasons.append(f"Outside the model's training input range: {', '.join(outside)}.")
        return result
    try:
        prediction = predict(bundle, row)
    except Exception:
        logger.warning("Classifier inference failed.")
        reasons.append("Classifier inference failed. Review the patient manually.")
        return result
    result["scores"] = {target: prediction[f"{target}_score"] for target in ("triage", "department")}
    if any(result["scores"][target] < bundle["thresholds"][target] for target in result["scores"]):
        reasons.append("A classifier score fell below the configured demonstration threshold.")
        return result
    return {
        **result, "status": "suggested", "priority": int(prediction["triage"]),
        "department": str(prediction["department"]),
        "source": "official_dataset_model" if bundle["source"] == "official" else "synthetic_demo_model",
        "features": [
            *result["features"], f"Age {intake.age}", f"Reported severity {intake.severity}/10",
            *[f"{label}: {row[key]:g}" for key, label in VITAL_LABELS.items()],
            *[f"{key.capitalize()} reported" for key in ("history", "conditions", "medications", "allergies")
              if row[f"{key}_reported"]],
        ],
    }
