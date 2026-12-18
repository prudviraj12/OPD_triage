"""Chronological split of the 21,455 labelled visits.

Training and development use arrivals before a cut-off day; the historical holdout is
August 27-29 (2,285 visits, 85 true emergencies). Shared by the benchmark and the experiments.
"""

from .official_data import labelled, read, require


def split(frame, day):
    return frame[frame.arrival_ts < f"2026-08-{day}"]


def data():
    f = labelled()
    require(
        len(f) == 21455
        and f.visit_id.is_unique
        and set(f.visit_id)
        == set(read("train_labels").visit_id)
        == set(read("intake_train").visit_id),
        "Visit mismatch",
    )
    require(
        len(split(f, 27)) == 19170
        and f.iloc[19170:].true_emergency.sum() == 85
        and len(split(f, 30)) == len(f),
        "Holdout mismatch",
    )
    return f
