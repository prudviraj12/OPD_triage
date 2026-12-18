# Model evaluation

Audience: judges and reviewers. Four kinds of numbers appear in this project. They are kept
apart here.

| Kind | What was scored | Ground truth? | Where |
|---|---|---|---|
| **A. Holdout benchmark (current rules)** | `hybrid/heads27.joblib`, a fit on visits before August 27, plus the current safety rules, on the 2,285 August 27–29 visits | Yes | `evaluate_models.bat` (recomputed on every run) |
| **B. Stored training report** | The same protocol at training time (December 11), **before** the multilingual rules | Yes | `reports/evaluation/h1_results.json`, shown in Management → Model evaluation |
| **C. Hidden-test predictions** | Production `h1.joblib` on 8,872 test visits | **No**. Organisers hold the labels | `submission/H1_predictions.csv` |
| **D. Research** | Alternative models and policies | Yes, on their own splits | `reports/experiments/`, `docs/research/` |

## Official scoring

`ml/evaluation/metrics.py` loads the organisers' `evaluate.py` from the official package unchanged.

- **Cost per visit**: missed emergency 20; under-triage 2 per level; over-triage 1 per level (capped
  at 4); abstaining on an assessable visit 1.5. Abstaining on a true emergency counts as a catch.
- **Primary score** = 0.6 × normalised safety + 0.2 × emergency recall + 0.1 × department accuracy
  + 0.1 × red-flag micro-F1, range [−0.6, 1.0].

## A. Holdout benchmark (current rules)

From `evaluate_models.bat`, run during this restructuring (December 19), identical to the run
before the restructuring:

| Metric (2,285 holdout visits) | Supplied baseline | H1 assistant |
|---|---:|---:|
| Official primary score | 0.427950 | **0.919181** |
| Normalised safety score | 0.382985 | 0.910839 |
| Emergency recall (including nurse referrals) | 49.41 % | **98.82 % (84 / 85)** |
| Missed true emergencies | 43 | **1** |
| Department accuracy | 63.96 % | 97.32 % |
| Red-flag micro-F1 | 0.353741 | 0.777143 |
| Emergency precision, predicted Levels 1–2 | 58.82 % | 71.43 % |
| Exact level accuracy (non-abstained) | 62.66 % | 95.51 % |
| Abstained | 30 (1.31 %) | 124 (5.43 %) |
| Non-emergency under-triage count | 274 | 24 |
| Over-triage count | 523 | 69 |

Cost components for the assistant: missed emergencies 20.0, under-triage 50.0, over-triage 106.0,
abstention 118.5. Four of the 84 caught emergencies were nurse referrals (ABSTAIN). The batch
file also prints "strict recall 94.12 %", which counts only visits predicted at Level 1–2 and
excludes referrals.

**Caveat:** the eight emergencies missed before the multilingual rules were examined when writing
those rules, so this holdout is no longer a fully blind estimate. On training visits before August 27,
the new rules escalated 138 visits, all reference Level 1–2, and removed 32 cardiac flags, all
correct removals.

**Remaining miss:** OPD-DRWUF9BB, reference Level 2, predicted Level 5. The complaint is "BP very
high x 1d + pain in head" with no BP recorded. A near-identical training complaint is labelled
Level 4, so intake text alone cannot separate them.

## B. Stored training report

`reports/evaluation/h1_results.json` (evaluated 2026-12-11) records the protocol in
[MODEL_TRAINING.md](MODEL_TRAINING.md): development tuning table, selected thresholds, holdout
metrics (primary 0.866704, recall 90.59 %, 8 missed), baseline, script cohorts and timings. It was
written before the multilingual rules and is **stale against A**. Regenerating it runs
`train()`, which also overwrites the production model, so it was left unchanged. The Management →
Model evaluation screen displays this file.

## C. Hidden-test submission

`generate_submission.bat` writes `submission/H1_predictions.csv` (8,872 rows:
`visit_id, triage_level, department, red_flags, confidence`). `validate_submission.bat` loads it with the
organisers' own `load_submission`, then checks the exact column order, one row for each of the 8,872
test IDs, canonical levels, known departments (blank only for ABSTAIN), known and unique red-flag
codes, and Emergency/Casualty for every Level 1–2 row. The current file is byte-identical to a fresh
prediction from the production model. Accuracy on these visits is unknown until the organisers
score it.

## Latency

`scripts/evaluation/benchmark_h1.py` writes `reports/performance/h1_latency.json`. The stored run
(50 routine visits, local ASGI test client, SQLite, no network) recorded: cold model load 581 ms;
warm pipeline 4.40 ms p50 and 6.18 ms p95; authenticated assessment request 16.78 ms p50 and
20.08 ms p95. The README quotes an earlier run (830 ms, 5.70 / 8.32 ms, 22.52 / 36.00 ms). Both are
single-machine measurements.

## D. Research

| Study | Write-up | Results |
|---|---|---|
| Controlled red-flag detector | [CONTROLLED_RESULTS.md](../research/CONTROLLED_RESULTS.md) | `reports/experiments/controlled_results.json` |
| Emergency study (joint thresholds, CatBoost, LightGBM) | [EMERGENCY_STUDY.md](../research/EMERGENCY_STUDY.md) | `emergency_study_results.json`, `emergency_joint_results.json` |
| Ensemble | [ENSEMBLE_RESULTS.md](../research/ENSEMBLE_RESULTS.md) | `ensemble_results.json` |
| Deep learning comparison | `reports/experiments/MODEL_COMPARISON.md` | `deep_learning_results.json`, `model_comparison.csv/png` |
| Regression diagnosis | [H1_REGRESSION_ANALYSIS.md](../research/H1_REGRESSION_ANALYSIS.md) | `h1_regression_results.json` |

None of these candidates replaced the production model.

## Reproduce (from `FULL_CODE`)

```bat
prepare_data.bat
baseline.bat
evaluate_models.bat
generate_submission.bat
validate_submission.bat
```
