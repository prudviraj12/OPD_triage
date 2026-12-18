"""Smart intake orchestration: extract → map → compare with the form → emergency preview."""
from ...schemas import EarlyCheck, Vitals
from . import conflict_resolver, entity_extractor, field_mapper


def emergency_preview(rules, current: dict, proposals: dict) -> dict:
    """Run the existing independent safety rules on everything known, including unverified
    proposals, so a possible emergency is surfaced immediately rather than after review."""
    complaint = " ".join(filter(None, [(current.get("complaint") or "").strip(),
                                       proposals.get("complaint", {}).get("value", "")])).strip()[:2000]
    vitals = {}
    for key in entity_extractor_vitals():
        for value in (current.get("vitals." + key), proposals.get("vitals." + key, {}).get("value")):
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            vitals[key] = number
            break

    def number(name):
        for value in (current.get(name), proposals.get(name, {}).get("value")):
            try:
                return int(float(value))
            except (TypeError, ValueError):
                continue
        return None

    age, months = number("age"), number("age_months")
    try:
        check = EarlyCheck(age=age if age is not None and 0 <= age <= 125 else None,
                           age_months=months if months is not None and 0 <= months <= 23 else None,
                           complaint=complaint, vitals=Vitals(**vitals))
    except ValueError:
        check = EarlyCheck(complaint=complaint)
    flags = rules.check(check)
    return {"emergency": bool(flags), "flags": flags, "rule_version": rules.version, "includes_unverified": True}


def entity_extractor_vitals():
    return ("systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2")


def analyse(sources: list[entity_extractor.SourceText], current: dict, verified: set[str], rules,
            structured: list[entity_extractor.Candidate] | None = None) -> dict:
    extracted = entity_extractor.extract(sources)
    candidates = extracted["candidates"] + list(structured or [])
    mapped = field_mapper.map_fields(candidates)
    return {
        "fields": conflict_resolver.resolve(mapped["proposals"], current, verified),
        "historical": mapped["historical"],
        "not_found": mapped["not_found"],
        "document": mapped["meta"],
        "symptoms": extracted["symptoms"],
        "statements": extracted["statements"],
        "emergency": emergency_preview(rules, current, mapped["proposals"]),
        "disclaimer": "Proposed by automated extraction. Every value must be checked by the nurse before use.",
    }


def form_context(current_json: str, verified_json: str) -> tuple[dict, set[str]]:
    """Parse the form snapshot sent with an upload (multipart field). Invalid input → empty."""
    import json
    try:
        current = json.loads(current_json or "{}") if len(current_json or "") <= 20000 else {}
        verified = json.loads(verified_json or "[]") if len(verified_json or "") <= 2000 else []
    except ValueError:
        return {}, set()
    if not isinstance(current, dict) or not isinstance(verified, list):
        return {}, set()
    current = {str(k)[:40]: str(v)[:2000] for k, v in list(current.items())[:60] if v not in (None, "")}
    return current, {str(v)[:40] for v in verified[:40]}
