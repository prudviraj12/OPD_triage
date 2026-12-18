"""Chronological threshold selection, holdout report and the full refit of the production model.

Running this overwrites ml/saved_models/h1.joblib. The finalized artifact is fingerprinted and
must not be replaced; see docs/machine_learning/MODEL_TRAINING.md."""

import json
from datetime import datetime, timezone
from time import perf_counter

import joblib

from ..data_processing.official_data import MODEL, REPORT, labelled, prepare, read
from ..evaluation.evaluate import baseline
from ..evaluation.metrics import score
from ..inference.predictor import predict
from ..models.predictor import Predictor


def train():
    prepare()
    frame = labelled()
    early = frame.arrival_ts < "2026-08-23"
    before_holdout = frame.arrival_ts < "2026-08-27"
    dev, hold = frame[~early & before_holdout], frame[~before_holdout]
    codes = read("red_flag_codes").code
    scores = []
    for family in ("logistic", "sgd"):
        model = Predictor(codes, family).fit(frame[early])
        for emergency, flag in [(0.12, 0.40), (0.20, 0.55), (0.30, 0.70)]:
            model.emergency_threshold, model.flag_threshold = emergency, flag
            metrics = score(dev, predict(dev, model), "dev")
            scores.append(
                dict(
                    family=family,
                    emergency=emergency,
                    flag=flag,
                    primary=metrics["primary_score"],
                    abstention=metrics["abstention_rate"],
                )
            )
    best = max(scores, key=lambda option: option["primary"])
    model = Predictor(codes, best["family"]).fit(frame[before_holdout])
    model.emergency_threshold, model.flag_threshold = best["emergency"], best["flag"]
    start = perf_counter()
    pred = predict(hold, model)
    elapsed = perf_counter() - start
    metrics = score(hold, pred, "holdout")
    # The package has no language labels. Report observable script cohorts.
    devanagari = hold.chief_complaint.str.contains(r"[\u0900-\u097f]").to_numpy()
    scripts = {}
    for group, mask in (
        ("contains_devanagari", devanagari),
        ("other_text", ~devanagari),
    ):
        if mask.any():
            scripts[group] = score(hold[mask], pred[mask], "script-" + group)

    start = perf_counter()
    reference = baseline(hold)
    baseline_seconds = perf_counter() - start
    report = dict(
        evaluated_at=datetime.now(timezone.utc).isoformat(),
        script_cohorts=scripts,
        tuning=scores,
        selected=best,
        validation=metrics,
        baseline=score(hold, reference, "baseline-holdout"),
        prediction_seconds=elapsed,
        baseline_seconds=baseline_seconds,
        holdout_dates=["2026-08-27", "2026-08-29"],
        source="TalentAP H1 synthetic labelled visits",
    )
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2))
    print(json.dumps(best), metrics["primary_score"], flush=True)
    model = Predictor(codes, best["family"]).fit(frame)
    model.emergency_threshold, model.flag_threshold = best["emergency"], best["flag"]
    MODEL.parent.mkdir(exist_ok=True, parents=True)
    temp = MODEL.with_suffix(".tmp")
    joblib.dump(model, temp, compress=3)
    temp.replace(MODEL)
