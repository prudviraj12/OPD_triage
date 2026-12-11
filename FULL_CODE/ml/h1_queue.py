"""Two non-preemptive first-contact doctors starting at 08:00 each day."""

import json
from heapq import heappop, heappush

import pandas as pd

from .h1_data import ROOT, SUB, WORK, read


def schedule(day, priority):
    day = day.sort_values(["arrival_ts", "token_no"])
    opening = pd.Timestamp(str(day.iloc[0].opd_date) + " 08:00")
    rows = list(day.itertuples(index=False))
    arrivals = [
        (pd.Timestamp(r.arrival_ts) - opening).total_seconds() / 60 for r in rows
    ]
    doctors = [0.0, 0.0]
    waiting = []
    cursor = 0
    waits = {}
    while cursor < len(rows) or waiting:
        now = heappop(doctors)
        if not waiting:
            now = max(now, arrivals[cursor])
        while cursor < len(rows) and arrivals[cursor] <= now:
            p = rows[cursor].triage_level
            rank = 2 if str(p) == "ABSTAIN" else int(p)
            heappush(waiting, (rank if priority else 0, cursor))
            cursor += 1
        _, i = heappop(waiting)
        waits[rows[i].visit_id] = now - arrivals[i]
        heappush(doctors, now + rows[i].consult_minutes)
    return waits, sum(r.consult_minutes for r in rows), 2 * max(doctors)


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
    (ROOT / "ml/h1_simulation.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
