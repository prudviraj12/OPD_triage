"""Abstention: visits that cannot be assessed safely are sent to a nurse now."""

from .red_flags import normal


EMPTY = {
    "",
    "doctor ko dikhana hai",
    "language not understood",
    "opd",
    "same",
    "check",
    "na",
    "nil",
    "xx",
    "unknown",
    "dikhana hai",
    "dr ko dikhana hai",
    "doctor se milna hai",
    "opd ticket",
    "patient not able to explain",
    "pt lang not understood",
    "asdf",
}


def review_reason(row, audit):
    text = normal(row.get("chief_complaint"))
    count = sum(
        audit[key]["value"] is not None
        for key in ("bp_systolic", "pulse_bpm", "temp_c", "spo2_pct")
    )
    if count <= 1 and (text in EMPTY or not any(c.isalpha() for c in text)):
        return "Insufficient complaint and usable measurements"
    if any(item["status"] in ("suspicious", "invalid") for item in audit.values()):
        return "Recheck conflicting or implausible measurements"
    if row.get("age_years") in (0, "0") and row.get("age_months") in ("", None):
        return "Confirm infant age in months"
