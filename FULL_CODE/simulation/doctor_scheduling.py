"""Two non-preemptive first-contact doctors starting at 08:00 each day.

``schedule(day, priority=False)`` is first-come-first-served by arrival time and token order;
``priority=True`` serves the lowest predicted level first, ABSTAIN as level 2."""

from heapq import heappop, heappush

import pandas as pd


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
