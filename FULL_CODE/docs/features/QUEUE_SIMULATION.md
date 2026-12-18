# Queue simulation

Audience: judges. This addresses the HC-01 stretch goal: compare first-come-first-served (FCFS)
with priority scheduling for two first-contact doctors, using the official arrival log.

Code: `FULL_CODE/simulation/doctor_scheduling.py` (`schedule`) and `wait_time_analysis.py`
(`compare`, `simulate`). Run with `simulate_queue.bat` (`python -m ml.h1 simulate`). It writes
`reports/simulation/h1_simulation.json`.

## Model

- Each OPD day opens at 08:00 with **two doctors**, both free.
- Visits are released at their official `arrival_ts`. Ties are broken by `token_no`.
- When a doctor becomes free, the next visit is taken from the waiting list:
  - **FCFS**: by arrival order.
  - **Priority**: lowest predicted level first, then arrival order. **ABSTAIN is treated as
    Level 2**, because it means immediate nurse review.
- Each consultation lasts the visit's recorded `consult_minutes`. There is no preemption.
- Assumptions: nurse processing time is zero; no backlog carries over between days; no ageing, so
  low-priority patients can wait long.
- Ground truth is used only **after** scheduling, to find true emergencies on the labelled holdout.
  The hidden cohort uses predicted emergency status.

```mermaid
flowchart TD
    S[08:00 both doctors free] --> N[Next doctor free at time t<br/>min-heap of doctor free times]
    N --> Q{Anyone waiting?}
    Q -- no --> J[Jump t to next arrival]
    J --> A
    Q -- yes --> A[Add all arrivals up to t to the waiting heap<br/>key = level or 0 for FCFS, then arrival index]
    A --> P[Pop the best visit<br/>wait = t − arrival]
    P --> B[Doctor busy until t + consult_minutes]
    B --> E{Visits left?}
    E -- yes --> N
    E -- no --> R[Waits, busy time, capacity]
```

## Results (stored report)

### Labelled holdout, August 27–29 (2,285 visits; true Level 1–2 visits)

| Emergency wait (minutes) | FCFS | Priority |
|---|---:|---:|
| Mean | 14.21 | **0.89** (−93.7 %) |
| Median | 2.93 | 0.23 |
| p90 | 46.84 | 0.68 |
| p95 | 50.91 | 0.80 |
| Maximum | 58.00 | 51.98 |
| Non-emergency mean | 16.98 | 17.52 |
| Doctor utilisation | 87.2 % | 87.2 % |

The 51.98-minute maximum under priority scheduling is the one missed emergency (OPD-DRWUF9BB),
queued at Level 5. A missed emergency can still wait long. Level 5 patients wait 49.1 minutes on
average under priority scheduling, against 17.0 under FCFS.

### Hidden test cohort (8,872 visits; predicted Level 1–2)

| Predicted-emergency wait (minutes) | FCFS | Priority |
|---|---:|---:|
| Mean | 39.24 | 0.30 |
| Maximum | 130.23 | 1.45 |
| Non-emergency mean | 39.58 | 41.27 |
| Level 5 mean | 38.92 | 122.32 |

These hidden-cohort figures use **predicted** priorities and have no ground truth. They show how
the schedule behaves, not how many real emergencies were helped.

## Tests

`tests/machine_learning/test_h1.py::test_two_doctors_and_fifo_ties` checks two-doctor capacity and
FIFO tie-breaking.
