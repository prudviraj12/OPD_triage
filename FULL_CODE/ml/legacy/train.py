import argparse
import json
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.pipeline import Pipeline
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from backend.app.core.config import Settings
from ml.legacy.legacy_rules import SafetyRules
from backend.app.schemas import VITAL_LABELS
from ml.legacy.legacy_assessment import NUMERIC_FEATURES
from backend.app.services.assessments.language import ComplaintProcessor

from .data import matrix, read_records, split_records
from .evaluate import measure
from .generate import DEFAULT_DATA


def train_classifier(data, target, labels, estimators, seed, validation, validation_target):
    lookup = {label: index for index, label in enumerate(labels)}
    encoded = np.array([lookup[label] for label in target])
    preprocessor = ColumnTransformer([("intake_features", "passthrough", NUMERIC_FEATURES)])
    training_features = preprocessor.fit_transform(data)
    validation_features = preprocessor.transform(validation)
    model = XGBClassifier(
        n_estimators=estimators, max_depth=4, learning_rate=0.10,
        subsample=0.9, colsample_bytree=0.9, n_jobs=2, random_state=seed,
        tree_method="hist", eval_metric="mlogloss" if len(labels) > 2 else "logloss", early_stopping_rounds=12,
    )
    model.fit(
        training_features, encoded, sample_weight=compute_sample_weight("balanced", encoded),
        eval_set=[(validation_features, np.array([lookup[label] for label in validation_target]))], verbose=False,
    )
    return Pipeline([("features", preprocessor), ("classifier", model)])


def train(args, settings: Settings) -> dict:
    records, duplicates = read_records(args.input, args.mapping)
    partitions = split_records(records, args.seed)
    training, validation = partitions["train"], partitions["validation"]
    x_train, x_validation = matrix(training), matrix(validation)
    y_triage = [record.triage for record in training]
    y_department = [record.department for record in training]
    triage_labels, departments = sorted(set(y_triage)), sorted(set(y_department))
    if triage_labels != list(range(1, 6)) or len(departments) < 2:
        raise ValueError("Training requires all five triage levels and at least two departments.")
    if set(record.department for record in records) - set(departments):
        raise ValueError("Every department label must have examples in the training partition.")
    bundle = {
        "run_id": uuid4().hex, "source": args.source, "feature_names": NUMERIC_FEATURES,
        "triage_labels": triage_labels, "department_labels": departments,
        "thresholds": {"triage": args.triage_threshold, "department": args.department_threshold},
        "ranges": {key: (float(x_train[key].min()), float(x_train[key].max()))
                   for key in ("age", *VITAL_LABELS) if x_train[key].notna().any()},
        "baseline": DummyClassifier(strategy="most_frequent").fit(x_train, y_triage),
        "triage": train_classifier(x_train, y_triage, triage_labels, args.estimators, args.seed, x_validation, [row.triage for row in validation]),
        "department": train_classifier(x_train, y_department, departments, args.estimators, args.seed, x_validation, [row.department for row in validation]),
    }
    report = {
        "run_id": bundle["run_id"], "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "source": args.source, "file": args.input.name, "size": len(records),
            "duplicates_removed": duplicates,
            "split_method": "organiser" if any(row.raw.get("split") == "validation" for row in records) else
                            "organiser train/test with grouped validation" if "split" in records[0].raw else "patient-group seeded",
            "split": {key: len(rows) for key, rows in partitions.items()},
            "triage_counts": dict(sorted(Counter(row.triage for row in records).items())),
            "department_counts": dict(sorted(Counter(row.department for row in records).items())),
        },
        "training": {"seed": args.seed, "maximum_estimators": args.estimators, "thresholds": bundle["thresholds"]},
        "metrics": measure(bundle, partitions["test"], SafetyRules.load(settings.rules_path), ComplaintProcessor(settings.nlp_path)),
    }
    args.models_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.models_dir) as staging:
        staged = Path(staging)
        joblib.dump(bundle, staged / "models.joblib")
        pd.DataFrame([record.raw for record in partitions["test"]]).to_csv(staged / "holdout.csv", index=False, encoding="utf-8")
        (staged / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for name in ("holdout.csv", "models.joblib", "report.json"):
            (staged / name).replace(args.models_dir / name)
    return report


def main():
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description="Train and evaluate the two local OPD demonstration classifiers.")
    parser.add_argument("--input", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--source", choices=("synthetic", "official"), required=True)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--models-dir", type=Path, default=settings.model_dir)
    parser.add_argument("--seed", type=int, default=1887)
    parser.add_argument("--estimators", type=int, default=90)
    parser.add_argument("--triage-threshold", type=float, default=0.53)
    parser.add_argument("--department-threshold", type=float, default=0.60)
    args = parser.parse_args()
    if args.estimators < 1 or not all(0 <= value <= 1 for value in (args.triage_threshold, args.department_threshold)):
        parser.error("Use a positive estimator count and thresholds between zero and one.")
    try:
        report = train(args, settings)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    metrics = report["metrics"]
    print(f"Trained on {report['dataset']['size']} {args.source} records. Held-out accuracy was {metrics['triage']['accuracy']:.1%} for triage and {metrics['department']['accuracy']:.1%} for department.")
    print(f"Measured results: {args.models_dir / 'report.json'}")


if __name__ == "__main__":
    main()
