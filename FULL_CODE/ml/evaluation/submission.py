"""Validation of the hidden-test submission against the official schema and catalogue."""

import pandas as pd

from ..data_processing.official_data import OUTPUT, PACK, SUB, read, require
from .metrics import module


def validate(path=SUB):
    scorer = module(PACK / "evaluate.py")
    output = scorer.load_submission(path)
    ids = read("intake_test").visit_id
    require(
        list(pd.read_csv(path, nrows=0)) == OUTPUT
        and len(output) == len(ids) == 8872
        and set(output.visit_id) == set(ids),
        "Submission ID or column mismatch",
    )
    require(
        output.triage_level.isin(["1", "2", "3", "4", "5", "ABSTAIN"]).all(),
        "Use canonical priority values",
    )
    departments = set(read("departments").department)
    require(
        (
            output.department.isin(departments)
            | (output.department.eq("") & output.triage_level.eq("ABSTAIN"))
        ).all(),
        "Unknown department",
    )
    codes = set(read("red_flag_codes").code)
    for raw in output.red_flags:
        flags = raw.split(";") if raw else []
        require(
            set(flags) <= codes and len(set(flags)) == len(flags),
            "Unknown, empty or duplicate red-flag code",
        )
    require(
        output.loc[output.p_level.isin([1, 2]), "department"]
        .eq("Emergency/Casualty")
        .all(),
        "Emergency routing mismatch",
    )
    print(f"Validated {len(output)} unique test visits.")
