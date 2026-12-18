import argparse
import json
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from backend.app.core.config import Settings
from ml.legacy.legacy_rules import SafetyRules
from ml.legacy.legacy_assessment import assess, predict
from backend.app.services.assessments.language import ComplaintProcessor

from .data import Record, matrix, read_records


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def classification(actual, predicted, labels):
    precision, recall, f1, _ = precision_recall_fscore_support(
        actual, predicted, average="macro", labels=labels, zero_division=0,
    )
    return {
        "accuracy": float(accuracy_score(actual, predicted)), "precision_macro": float(precision),
        "recall_macro": float(recall), "f1_macro": float(f1), "labels": list(labels),
        "confusion_matrix": confusion_matrix(actual, predicted, labels=labels).tolist(),
    }


def latency(times):
    return {"p50_ms": float(np.median(times)), "p95_ms": float(np.percentile(times, 95))}


def measure(bundle: dict, records: list[Record], rules: SafetyRules, processor: ComplaintProcessor) -> dict:
    if not records:
        raise ValueError("A nonempty holdout is required.")
    data = matrix(records)
    truth_triage = np.array([record.triage for record in records])
    truth_department = [record.department for record in records]
    trained_triage, trained_department, model_times, system_times, decisions, rules_triggered = [], [], [], [], [], []
    holder = SimpleNamespace(get=lambda: bundle)
    predict(bundle, data.iloc[0].to_dict())
    processor.extract(records[0].intake.complaint, records[0].intake.language)
    for record, row in zip(records, data.to_dict(orient="records"), strict=True):
        start = perf_counter()
        prediction = predict(bundle, row)
        model_times.append(1000 * (perf_counter() - start))
        trained_triage.append(prediction["triage"])
        trained_department.append(prediction["department"])

        start = perf_counter()
        flags = rules.check(record.intake)
        result = assess(record.intake, rules, processor, holder, flags)
        system_times.append(1000 * (perf_counter() - start))
        decisions.append(result)
        rules_triggered.append(bool(flags))

    predicted_levels = np.array(trained_triage)
    correct_department = np.array(trained_department) == np.array(truth_department)
    emergency = truth_triage == 1
    system_levels = np.array([result["priority"] or 0 for result in decisions])
    suggested = system_levels > 0
    languages = {}
    for language in sorted({item["language"] for item in decisions}):
        selection = np.array([item["language"] == language for item in decisions])
        languages[language] = {
            "records": int(selection.sum()),
            "model_triage_accuracy": float(np.mean(predicted_levels[selection] == truth_triage[selection])),
            "model_department_accuracy": float(np.mean(correct_department[selection])),
            "system_triage_accuracy_among_recommendations": ratio(int(np.sum(selection & (system_levels == truth_triage))), int(np.sum(selection & suggested))),
            "abstention_rate": 1 - float(np.mean(suggested[selection])),
            "system_emergency_recall": ratio(int(np.sum(selection & emergency & (system_levels == 1))), int(np.sum(selection & emergency))),
        }
    return {
        "records": len(records),
        "baseline_triage_accuracy": float(bundle["baseline"].score(data, truth_triage)),
        "triage": classification(truth_triage, trained_triage, tuple(range(1, 6))),
        "department": classification(truth_department, trained_department, bundle["department_labels"]),
        "emergency": {
            "reference_level_1_count": int(emergency.sum()),
            "model_recall": ratio(int(np.sum(emergency & (predicted_levels == 1))), int(emergency.sum())),
            "rules_recall": ratio(int(np.sum(emergency & np.array(rules_triggered))), int(emergency.sum())),
            "system_recall": ratio(int(np.sum(emergency & (system_levels == 1))), int(emergency.sum())),
        },
        "under_triage_rate": float(np.mean(predicted_levels > truth_triage)),
        "over_triage_rate": float(np.mean(predicted_levels < truth_triage)),
        "system_under_triage_rate_among_recommendations": ratio(int(np.sum(suggested & (system_levels > truth_triage))), int(suggested.sum())),
        "system_over_triage_rate_among_recommendations": ratio(int(np.sum(suggested & (system_levels < truth_triage))), int(suggested.sum())),
        "abstention_rate": 1 - float(np.mean(suggested)),
        "model_latency": latency(model_times), "system_latency": latency(system_times),
        "languages": languages, "rules_version": rules.version,
        "nlp_mode": "local_transformers" if processor.model_path and not processor.load_failed else
                    "fallback_after_nlp_failure" if processor.load_failed else "demo_lexicon",
        "latency_scope": "Warm in-process inference. System timing includes safety rules, complaint processing, features, models and abstention.",
    }


def main():
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description="Re-run measured metrics on a frozen, group-separated holdout.")
    parser.add_argument("--models-dir", type=Path, default=settings.model_dir)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    bundle = joblib.load(args.models_dir / "models.joblib")
    holdout, _ = read_records(args.models_dir / "holdout.csv")
    report = json.loads((args.models_dir / "report.json").read_text(encoding="utf-8"))
    if report.get("run_id") != bundle.get("run_id"):
        parser.error("The model and report come from different training runs.")
    report["metrics"] = measure(bundle, holdout, SafetyRules.load(settings.rules_path), ComplaintProcessor(settings.nlp_path))
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
