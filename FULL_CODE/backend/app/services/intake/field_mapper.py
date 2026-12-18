"""Map extraction candidates onto the intake form fields.

* Single-value fields keep every distinct proposal so disagreements stay visible.
* List fields (conditions, medications, allergies, history) are merged without duplicates.
* Vital-sign candidates are split by time: only "current" readings from speech or typing
  can become form proposals. Historical/reported readings go to ``historical`` and are
  never mapped to the vital-sign inputs.
* Fields with no information are listed in ``not_found``. They are never filled with a
  default or "normal" value.
"""
from .entity_extractor import Candidate

LABELS = {
    "name": "Patient name", "date_of_birth": "Date of birth", "age": "Age (years)", "age_months": "Age in months",
    "gender": "Sex", "pregnant": "Pregnancy status", "complaint": "Chief complaint",
    "duration_hours": "Symptom duration (hours)", "severity": "Reported severity (0–10)",
    "conditions": "Existing conditions", "medications": "Current medications", "allergies": "Known allergies",
    "history": "Medical history", "vitals.systolic": "Systolic BP", "vitals.diastolic": "Diastolic BP",
    "vitals.heart_rate": "Heart rate", "vitals.respiratory_rate": "Respiratory rate",
    "vitals.temperature": "Temperature", "vitals.spo2": "Oxygen saturation",
}
LIST_FIELDS = ("conditions", "medications", "allergies", "history")
CORE = ("age", "gender", "complaint", "duration_hours", "severity", "conditions", "medications", "allergies",
        "vitals.systolic", "vitals.diastolic", "vitals.heart_rate", "vitals.respiratory_rate",
        "vitals.temperature", "vitals.spo2")


def form_text(value) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def evidence(candidate: Candidate) -> dict:
    return {"source": candidate.source, "evidence": candidate.evidence, "confidence": candidate.confidence,
            "notes": candidate.notes}


def map_fields(candidates: list[Candidate]) -> dict:
    proposals: dict[str, dict] = {}
    historical, meta = [], {}
    for candidate in candidates:
        if candidate.field == "document_date":
            meta["document_date"] = candidate.value
            continue
        if candidate.field.startswith("vitals.") and (candidate.temporal != "current" or candidate.source == "ocr"):
            historical.append({"field": candidate.field, "label": LABELS[candidate.field], "value": candidate.value,
                               "display": candidate.display, "temporal": candidate.temporal or "historical",
                               **evidence(candidate)})
            continue
        entry = proposals.setdefault(candidate.field, {"field": candidate.field, "label": LABELS[candidate.field],
                                                       "options": [], "list": candidate.field in LIST_FIELDS})
        text = form_text(candidate.value)
        option = next((o for o in entry["options"] if o["value"].casefold() == text.casefold()), None)
        if option is None:
            option = {"value": text, "display": candidate.display, "sources": [], "needs_review": False}
            entry["options"].append(option)
        option["sources"].append(evidence(candidate))
        option["needs_review"] = option["needs_review"] or candidate.needs_review
    for entry in proposals.values():
        if entry["list"]:
            items = [o["value"] for o in entry["options"]]
            entry["value"] = "; ".join(items)
            entry["needs_review"] = any(o["needs_review"] for o in entry["options"])
        else:
            entry["value"] = entry["options"][0]["value"]
            entry["needs_review"] = any(o["needs_review"] for o in entry["options"])
        confidences = [s["confidence"] for o in entry["options"] for s in o["sources"] if s["confidence"] is not None]
        entry["confidence"] = min(confidences) if confidences else None
        entry["sources"] = sorted({s["source"] for o in entry["options"] for s in o["sources"]})
    if "document_date" in meta:
        for item in historical:
            item["document_date"] = meta["document_date"]
    not_found = [{"field": key, "label": LABELS[key]} for key in CORE if key not in proposals]
    return {"proposals": proposals, "historical": historical, "not_found": not_found, "meta": meta}
