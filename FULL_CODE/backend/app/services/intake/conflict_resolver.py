"""Compare proposals with what is already in the form. Never overwrite silently.

Status per field:
* ``new``       – the form field is empty; the proposal can be accepted.
* ``matches``   – the form already holds the same value; nothing to do.
* ``addition``  – list field: the proposal adds items to what the nurse entered (merged
                  value offered, still needs acceptance).
* ``conflict``  – the form holds a different value, the field was verified by the nurse,
                  or two sources disagree. The nurse must choose; no default is applied.
"""
import re


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip().casefold()


def _items(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"[;,\n]+", value or "") if part.strip()]


def resolve(proposals: dict[str, dict], current: dict[str, str], verified: set[str]) -> list[dict]:
    rows = []
    for field, entry in proposals.items():
        existing = (current.get(field) or "").strip()
        row = {**entry, "current": existing or None, "status": "new", "reason": None}
        disagreement = not entry["list"] and len(entry["options"]) > 1
        if disagreement:
            row["status"], row["reason"] = "conflict", "Sources disagree. Choose the correct value."
        elif existing and entry["list"]:
            have = {_norm(item) for item in _items(existing)}
            extra = [item for item in _items(entry["value"]) if _norm(item) not in have]
            if not extra:
                row["status"] = "matches"
            elif field in verified:
                row["status"], row["reason"] = "conflict", "The nurse verified this field. Review the additional items."
                row["value"] = "; ".join([existing, *extra])
            else:
                row["status"], row["reason"] = "addition", "Adds items to the existing entry."
                row["value"] = "; ".join([existing, *extra])
        elif existing:
            if _norm(existing) == _norm(entry["value"]):
                row["status"] = "matches"
            else:
                row["status"] = "conflict"
                row["reason"] = ("The nurse verified a different value." if field in verified
                                 else "The form already contains a different value.")
        rows.append(row)
    order = {"conflict": 0, "new": 1, "addition": 2, "matches": 3}
    return sorted(rows, key=lambda row: (order[row["status"]], row["field"]))
