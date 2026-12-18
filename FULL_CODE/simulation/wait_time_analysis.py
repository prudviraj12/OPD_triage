"""FCFS versus priority waiting times on the labelled holdout and the hidden test arrivals."""

import json

import pandas as pd

from ml.data_processing.official_data import SIMULATION_REPORT, SUB, WORK, read

from .doctor_scheduling import schedule


def compare(frame, column):
    result = {}
    for policy in ("FCFS", "Priority"):
        waits = {}
        busy = capacity = 0.0
        for _, day in frame.groupby("opd_date"):
            w, b, c = schedule(day, policy == "Priority")
            waits.update(w)
            busy += b
            capacity += c
        delay = frame.visit_id.map(waits)
        emergency = frame[column].astype(str).isin(["1", "2"])
        em = delay[emergency]
        result[policy] = dict(
            mean=em.mean(),
            median=em.median(),
            p90=em.quantile(0.90),
            p95=em.quantile(0.95),
            maximum=em.max(),
            non_emergency_mean=delay[~emergency].mean(),
            by_level=delay.groupby(frame[column]).mean().to_dict(),
            utilisation=busy / capacity,
        )
    diff = result["FCFS"]["mean"] - result["Priority"]["mean"]
    result.update(
        reduction_minutes=diff, improvement_pct=100 * diff / result["FCFS"]["mean"]
    )
    return result


def simulate():
    log = read("arrival_log")

    def cohort(path):
        preds = pd.read_csv(path, usecols=["visit_id", "triage_level"])
        return preds.merge(log, on="visit_id", validate="one_to_one")

    hold = cohort(WORK / "holdout.csv").merge(
        read("train_labels")[["visit_id", "triage_level"]].rename(
            columns={"triage_level": "truth"}
        ),
        on="visit_id",
        validate="one_to_one",
    )
    result = dict(
        labelled_holdout=compare(hold, "truth"),
        hidden_predicted=compare(cohort(SUB), "triage_level"),
    )
    SIMULATION_REPORT.parent.mkdir(parents=True, exist_ok=True)
    SIMULATION_REPORT.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
