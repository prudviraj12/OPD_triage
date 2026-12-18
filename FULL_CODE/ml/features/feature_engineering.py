"""Intake-only features: normalised complaint text and cleaned structured attributes."""

from ..safety.red_flags import normal


def features(row, audit):
    text = normal(row.get("chief_complaint"))
    context = " ".join(
        normal(row.get(k)) for k in ("known_conditions", "current_medications")
    )
    age = float(row["age_years"])
    attributes = {
        "age": age / 100,
        "age_band": str(int(age) // 5),
        "child": float(age < 12),
    }
    for key in ("sex", "pregnant", "arrival_mode"):
        attributes[key] = str(row.get(key) or "unknown")
    if row.get("age_months") not in (None, ""):
        attributes["months"] = float(row["age_months"]) / 24
    for key, value in audit.items():
        attributes[key + "_state"] = value["status"]
        if value["value"] is not None:
            attributes[key] = value["value"] / 100
            attributes[key + "_band"] = str(
                int(value["value"] // (1 if key == "temp_c" else 5))
            )
    return text + " conditions " + context, attributes
