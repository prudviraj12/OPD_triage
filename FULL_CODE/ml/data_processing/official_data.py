"""Official H1 package preparation, schema and integrity checks, and project paths."""

from pathlib import Path
import json
import os
import zipfile

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]  # FULL_CODE
PROJECT = ROOT.parent if ROOT.name == "FULL_CODE" else ROOT
PACK = Path(os.getenv("H1_PACKAGE", PROJECT / ".opd/official/H1_OPD_Triage_Assistant"))
WORK = PROJECT / ".opd/h1"
MODEL = Path(os.getenv("OPD_MODEL_DIR") or ROOT / "ml/saved_models") / "h1.joblib"
# Historical checkpoint used by the August 27-29 holdout benchmark (evaluate_models.bat).
HYBRID_DIR = ROOT / "ml/saved_models/hybrid"
REPORTS = ROOT / "reports"
REPORT = REPORTS / "evaluation/h1_results.json"
SIMULATION_REPORT = REPORTS / "simulation/h1_simulation.json"
LATENCY_REPORT = REPORTS / "performance/h1_latency.json"
EXPERIMENT_REPORTS = REPORTS / "experiments"
SUB = (
    ROOT.parent if ROOT.name == "FULL_CODE" else ROOT
) / "submission/H1_predictions.csv"
INPUT = "visit_id arrival_ts age_years age_months sex pregnant arrival_mode bp_systolic bp_diastolic pulse_bpm temp_c spo2_pct chief_complaint known_conditions current_medications".split()
OUTPUT = "visit_id triage_level department red_flags confidence".split()


def read(name):
    return pd.read_csv(PACK / "data" / (name + ".csv"), keep_default_na=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def prepare():
    if not (PACK / "README.md").exists():
        archive = next(
            (
                p
                for p in (
                    ROOT / "H1_OPD_Triage_Assistant.zip",
                    ROOT.parent / "H1_OPD_Triage_Assistant.zip",
                )
                if p.exists()
            ),
            None,
        )
        if archive is None:
            raise FileNotFoundError(
                "Place H1_OPD_Triage_Assistant.zip beside setup.bat or set H1_PACKAGE to its extracted directory."
            )
        with zipfile.ZipFile(archive) as source:
            for entry in source.namelist():
                require(
                    PACK.resolve() in (PACK.parent / entry).resolve().parents
                    or (PACK.parent / entry).resolve() == PACK.resolve(),
                    "Unexpected ZIP member",
                )
            source.extractall(PACK.parent)
    frame = labelled()
    test_path = PACK / "data/intake_test.csv"
    test = pd.read_csv(test_path, usecols=["visit_id"], keep_default_na=False)
    arrivals = read("arrival_log")
    require(
        list(pd.read_csv(test_path, nrows=0)) == INPUT
        and test.visit_id.is_unique
        and len(test) == 8872,
        "Invalid test schema or IDs",
    )
    require(not set(test.visit_id) & set(frame.visit_id), "Training/test overlap")
    require(
        arrivals.visit_id.is_unique
        and set(arrivals.visit_id) == set(test.visit_id) | set(frame.visit_id),
        "Arrival IDs mismatch",
    )
    require(
        arrivals.token_no.ge(1).all() and arrivals.consult_minutes.gt(0).all(),
        "Invalid arrival log",
    )
    WORK.mkdir(parents=True, exist_ok=True)
    stats = {
        key: frame[key].value_counts().to_dict()
        for key in (
            "triage_level",
            "department",
            "assessable",
            "sex",
            "arrival_mode",
            "pregnant",
        )
    }
    stats.update(
        missing=frame.eq("").sum().to_dict(),
        red_flags=frame.red_flags.str.split(";").explode().value_counts().to_dict(),
        duplicate_intake_rows=int(frame[INPUT[1:]].duplicated().sum()),
        true_emergencies=int(frame.true_emergency.sum()),
        train=len(frame),
        test=len(test),
        arrivals=len(arrivals),
    )
    (WORK / "data-audit.json").write_text(json.dumps(stats, indent=2))
    return stats


def labelled():
    data, labels = read("intake_train"), read("train_labels")
    require(
        list(labels)
        == "visit_id triage_level department true_emergency red_flags assessable".split(),
        "Invalid label schema",
    )
    require(
        labels.visit_id.is_unique and data.visit_id.is_unique,
        "Duplicate labelled visit ID",
    )
    require(
        data.age_years.between(0, 125).all() and (data.age_years % 1 == 0).all(),
        "Invalid age in years",
    )
    months = pd.to_numeric(data.age_months.replace("", None), errors="raise").dropna()
    require(
        months.between(0, 23).all()
        and (months // 12 == data.loc[months.index, "age_years"]).all(),
        "Invalid age in months",
    )
    require(
        list(data) == INPUT
        and len(data) == 21455
        and set(data.visit_id) == set(labels.visit_id),
        "Missing training visits or invalid schema",
    )
    frame = data.merge(labels, on="visit_id", validate="one_to_one")
    require(
        frame.visit_id.ne("").all()
        and frame.triage_level.isin(range(1, 6)).all()
        and frame.assessable.isin([0, 1]).all(),
        "Invalid ID or label",
    )
    require(
        (frame.true_emergency == frame.triage_level.le(2)).all(),
        "Emergency label mismatch",
    )
    require(
        frame.department.isin(read("departments").department).all(),
        "Unknown department",
    )
    require(
        set(frame.red_flags.str.split(";").explode())
        <= set(read("red_flag_codes").code) | {""},
        "Unexpected red flag",
    )
    require(
        frame.sex.isin(["M", "F", "Other"]).all()
        and frame.pregnant.isin(["", "unknown", "Y", "N"]).all(),
        "Invalid demographic category",
    )
    require(
        frame.arrival_mode.isin(
            ["walk-in", "brought by family", "ambulance-referred"]
        ).all(),
        "Invalid arrival mode",
    )
    for key in INPUT[2:4] + INPUT[7:12]:
        pd.to_numeric(frame[key].replace("", None), errors="raise")
    pd.to_datetime(frame.arrival_ts, errors="raise")
    return frame.sort_values("arrival_ts").reset_index(drop=True)
