"""Shared decision function for the nurse workspace, the API and the batch submission."""

import logging

import numpy as np
import pandas as pd

from ..data_processing.official_data import OUTPUT
from ..safety.abstention import review_reason
from ..safety.escalation_rules import rules
from ..safety.vital_validation import clean


def decide(rows, get_model, previous=None):
    audits = [clean(r) for r in rows]
    output, pending = [], []
    for i, (row, audit) in enumerate(zip(rows, audits)):
        evidence = rules(row, audit)
        if previous:
            seen = {item["id"] for item in evidence}
            evidence.extend(item for item in previous if item["id"] not in seen)
        floor = min((e.get("level", 1) for e in evidence), default=5)
        codes = sorted(e["id"] for e in evidence if e["id"].startswith("RF_"))
        result = dict(
            priority=None,
            department=None,
            red_flags=codes,
            evidence=evidence,
            audit=audit,
            confidence=None,
            reasons=[],
            source="manual_review",
        )
        if floor <= 2:
            result.update(
                priority=floor,
                department="Emergency/Casualty",
                source="emergency_rules",
            )
        else:
            reason = review_reason(row, audit)
            if reason:
                result["reasons"].append(reason)
            else:
                pending.append(i)
        output.append(result)
    if not pending:
        return output
    model = get_model()
    if model is None:
        for i in pending:
            output[i]["reasons"].append("Model unavailable. Send to nurse now.")
        return output
    try:
        x = model.matrix([rows[i] for i in pending], [audits[i] for i in pending])
    except Exception:
        if not getattr(model, "neural", False):
            raise
        for i in pending:
            output[i]["reasons"].append("Model unavailable. Send to nurse now.")
        return output
    levels = model.level.predict_proba(x)
    departments = model.department.predict_proba(x)
    emergency = model.emergency.predict_proba(x)[:, 1]
    threshold, flag = model.emergency_threshold, model.flag_threshold
    hybrid = getattr(model, "hybrid", None)
    if hybrid is not None:
        try:
            risk = np.asarray(
                hybrid.predict(
                    [rows[i] for i in pending], [audits[i] for i in pending], x
                )
            )
            if risk.shape != emergency.shape or not np.all((risk >= 0) & (risk <= 1)):
                raise ValueError("Invalid hybrid probability")
            if not (0 < hybrid.threshold < 1 and 0 < hybrid.flag < 1):
                raise ValueError("Invalid hybrid thresholds")
            emergency, threshold, flag = risk, hybrid.threshold, hybrid.flag
        except Exception:
            logging.getLogger(__name__).exception(
                "Hybrid inference failed, using original LR policy"
            )
    flags = model.flags.predict_proba(x)
    for j, i in enumerate(pending):
        result = output[i]
        codes = [c for c, p in zip(model.codes, flags[j]) if p >= flag]
        probabilities = levels[j]
        prediction = int(model.level.classes_[probabilities.argmax()])
        floor = min((e["level"] for e in result["evidence"]), default=5)
        level = min(
            prediction,
            floor,
            2 if codes or emergency[j] >= threshold else 5,
        )
        dept = next(
            d
            for d in model.department.classes_[np.argsort(-departments[j])]
            if d != "Emergency/Casualty"
        )
        if level <= 2:
            dept = "Emergency/Casualty"
        elif float(rows[i]["age_years"]) < 12 and dept in (
            "General Medicine",
            "Pulmonology/Chest & TB",
        ):
            dept = "Paediatrics"
        result.update(
            priority=level,
            department=dept,
            red_flags=codes,
            model_priority=prediction,
            confidence=float(probabilities[level - 1]),
            source="official_dataset_model",
        )
        if level != prediction:
            result["reasons"].append(
                f"Priority changed from {prediction} to {level} by the safety policy."
            )
    return output


def predict(frame, model):
    rows = frame.to_dict("records")
    results = []
    for start in range(0, len(rows), 256):
        results.extend(decide(rows[start : start + 256], lambda: model))
    return pd.DataFrame(
        [
            (
                r["visit_id"],
                p["priority"] or "ABSTAIN",
                p["department"] or "",
                ";".join(p["red_flags"]),
                p["confidence"],
            )
            for r, p in zip(rows, results)
        ],
        columns=OUTPUT,
    )
