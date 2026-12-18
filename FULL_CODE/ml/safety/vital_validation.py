"""Measurement validation: plausible ranges, unit conversion and blood-pressure pairing."""

import math


RANGES = {
    "bp_systolic": (20, 260),
    "bp_diastolic": (20, 260),
    "pulse_bpm": (25, 250),
    "temp_c": (30, 45),
    "spo2_pct": (50, 100),
}


def clean(row):
    audit = {}
    for key, (low, high) in RANGES.items():
        raw = row.get(key)
        value = None
        status = "missing"
        if raw not in ("", None):
            try:
                value = float(raw)
            except (ValueError, TypeError):
                value = math.nan
            status = "valid"
            if key == "temp_c" and 86 <= value <= 113:
                value = round((value - 32) * 5 / 9, 6)
                status = "converted"
            if not low <= value <= high:
                status = (
                    "missing" if key.startswith("bp_") and value == 0 else "invalid"
                )
                value = None
        audit[key] = dict(raw=raw, value=value, status=status)
    s, d = (audit[k] for k in ("bp_systolic", "bp_diastolic"))
    if None in (s["value"], d["value"]) or s["value"] <= d["value"]:
        for item in (s, d):
            if item["value"] is not None:
                item.update(status="suspicious", value=None)
    return audit
