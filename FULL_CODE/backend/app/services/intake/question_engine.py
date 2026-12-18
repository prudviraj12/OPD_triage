"""Adaptive follow-up questions from approved templates.

Only questions whose field is still empty, that apply to this patient, and that were not
already answered or marked "unable to answer" are returned, in template order. The safety
engine is evaluated first on whatever is known, so an emergency alert is never delayed by
questions.
"""
import json
from pathlib import Path

TEMPLATES = json.loads(Path(__file__).with_name("question_templates.json").read_text(encoding="utf-8"))
VITAL_KEYS = ("systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2")


def _number(value):
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _filled(field: str, values: dict) -> bool:
    if field == "vitals":
        vitals = values.get("vitals") or {}
        unavailable = values.get("unavailable") or []
        return any(_number(vitals.get(key)) is not None or key in unavailable for key in VITAL_KEYS)
    value = values.get(field)
    if field == "gender":
        return value not in (None, "", "unspecified")
    return value not in (None, "")


def _applies(question: dict, values: dict) -> bool:
    rule = question.get("when") or {}
    age = _number(values.get("age"))
    if "age_below" in rule and not (age is not None and age < rule["age_below"]):
        return False
    if "age_between" in rule:
        low, high = rule["age_between"]
        if age is not None and not low <= age <= high:
            return False
    if "gender_not" in rule and values.get("gender") == rule["gender_not"]:
        return False
    if "has" in rule and not _filled(rule["has"], values):
        return False
    if rule.get("no_vitals") and _filled("vitals", values):
        return False
    return True


def localise(question: dict, language: str) -> dict:
    language = language if language in ("en", "hi", "te") else "en"
    result = {key: value for key, value in question.items() if key not in ("text", "when")}
    result["text"] = question["text"].get(language) or question["text"]["en"]
    result["text_en"] = question["text"]["en"]
    if "options" in question:
        result["options"] = [{"value": o["value"], "text": o["text"].get(language) or o["text"]["en"]}
                             for o in question["options"]]
    return result


def next_questions(values: dict, done: list[str], language: str = "en") -> dict:
    relevant = [q for q in TEMPLATES["questions"] if _applies(q, values)]
    answered = [q for q in relevant if q["id"] in done or _filled(q["field"], values)]
    pending = [localise(q, language) for q in relevant if q not in answered]
    return {"version": TEMPLATES["version"], "questions": pending,
            "progress": {"done": len(answered), "total": len(relevant)}}
