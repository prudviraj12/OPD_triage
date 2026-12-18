from types import SimpleNamespace

import pandas as pd
import pytest

from ml.legacy.data import read_records, split_records
from ml.legacy.generate import generate
from ml.legacy.train import train


def test_synthetic_generator_is_reproducible_and_group_separated(tmp_path):
    one = generate(200, 1887)
    pd.testing.assert_frame_equal(one, generate(200, 1887))
    csv = tmp_path / "dataset.csv"
    one.to_csv(csv, index=False)
    rows, duplicates = read_records(csv)
    assert duplicates == 0
    splits = split_records(rows, 1887)
    patient_groups = [{row.raw["patient_id"] for row in partition} for partition in splits.values()]
    assert sum(map(len, patient_groups)) == len(set.union(*patient_groups)) == 200


def test_column_mapping_and_duplicate_detection(tmp_path):
    raw = generate(20, 1887).rename(columns={"record_id": "encounter", "triage": "reference"})
    raw = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    path, mapping = tmp_path / "mapped.csv", tmp_path / "map.json"
    raw.to_csv(path, index=False)
    mapping.write_text('{"columns":{"record_id":"encounter","triage":"reference"}}', encoding="utf-8")
    rows, duplicates = read_records(path, mapping)
    assert len(rows) == 20 and duplicates == 1
    with pytest.raises(ValueError, match="Missing CSV columns"):
        read_records(path)


def test_reject_patient_leakage_in_provided_split(tmp_path):
    frame = generate(25, 1887)
    frame["split"] = ["train"] * 20 + ["validation"] * 3 + ["test"] * 2
    frame.loc[24, "patient_id"] = frame.loc[0, "patient_id"]
    path = tmp_path / "provided.csv"
    frame.to_csv(path, index=False)
    rows, _ = read_records(path)
    with pytest.raises(ValueError, match="multiple organiser-provided splits"):
        split_records(rows, 1887)


def test_training_generates_real_models_and_measured_report(app, tmp_path):
    data = tmp_path / "training.csv"
    generate(280, 1887).to_csv(data, index=False)
    args = SimpleNamespace(input=data, mapping=None, seed=1887, source="synthetic", models_dir=tmp_path / "artifacts",
                           estimators=14, triage_threshold=0.53, department_threshold=0.60)
    report = train(args, app.state.settings)
    assert report["dataset"]["size"] == 280
    assert report["dataset"]["source"] == "synthetic"
    assert sum(map(sum, report["metrics"]["triage"]["confusion_matrix"])) == report["metrics"]["records"]
    assert (args.models_dir / "models.joblib").is_file()
    assert (args.models_dir / "report.json").is_file()
