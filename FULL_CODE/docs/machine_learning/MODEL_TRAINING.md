# Model training

Audience: developers and reviewers.

> **Do not run `train_models.bat` or `python -m ml.h1 train` on the submission machine.** Training
> overwrites `ml/saved_models/h1.joblib`. The finalized artifact is fingerprinted
> (SHA-256 `afd3e9803936dc801c8febfa0e6d2ad0e7bc7288eb01c8ac82187be7022933bf`) and the application
> refuses any other file. A byte-identical backup is `ml/saved_models/h1-incumbent-afd3e9803936.joblib`.

This page records how the active model was produced (`ml/training/train.py`).

## Data

The official TalentAP H1 package (`H1_OPD_Triage_Assistant.zip`, not in Git) contains:

| Item | Count |
|---|---|
| Labelled synthetic visits (August 3–29, 2026) | 21,455 |
| Hidden-label test visits (August 30–September 9) | 8,872 |
| Arrival-log rows | 30,327 |
| Departments | 13 |
| Allowed red-flag codes | 30 |
| Training levels 1–5 | 89, 766, 3,959, 9,677, 6,964 |
| True emergencies / unassessable | 855 / 413 |

`prepare_data.bat` (`ml.h1 prepare`) extracts the package to `.opd/official/`, joins labels
one-to-one on `visit_id` and writes a data audit to `.opd/h1/data-audit.json`.

## Chronological protocol

```mermaid
gantt
    title Labelled visits by arrival date (2026)
    dateFormat YYYY-MM-DD
    axisFormat %b %d
    section Use
    Fit candidates             :a1, 2026-08-03, 2026-08-23
    Select thresholds (dev)    :a2, 2026-08-23, 2026-08-27
    Holdout (2,285 visits)     :a3, 2026-08-27, 2026-08-30
    section Final
    Production refit on all 21,455 :a4, 2026-08-03, 2026-08-30
```

1. Fit `Predictor` on visits before August 23 for two families: liblinear logistic regression and
   SGD logistic.
2. For each, score three threshold pairs (emergency, flag): (0.12, 0.40), (0.20, 0.55),
   (0.30, 0.70) on August 23–26 with the official scorer.
3. Select the best: **logistic, 0.12 / 0.40**, development primary score 0.846254. The best SGD
   candidate scored 0.7914.
4. Refit through August 26 and score August 27–29 once (the holdout).
5. Refit on all 21,455 labelled visits with the selected settings, and save `h1.joblib`
   atomically (`.tmp` then replace).

Some liblinear fits reach the 250-iteration limit. This is recorded and was accepted.

## Hyperparameters

| Part | Setting |
|---|---|
| Character TF-IDF | n-grams 2–5, `min_df=2`, sublinear TF, 75,000 features, weight ×3 |
| Word TF-IDF | n-grams 1–2, `min_df=2`, sublinear TF, weight ×2 |
| Structured | `DictVectorizer`, weight ×0.6 |
| Classifier | `LogisticRegression(C=9, solver="liblinear", dual=True, random_state=42, max_iter=250)` |
| Red flags | One-vs-rest with `class_weight="balanced"` |

## After a rule change

The multilingual red-flag rules and the post-negation rule were added after the model was trained.
They live in `ml/safety/` and run outside the model, so no retraining was needed and the artifact
fingerprint did not change. Their effect is measured in [MODEL_EVALUATION.md](MODEL_EVALUATION.md).

## Rebuilding the model on a fresh clone

The model file is not in Git (the organisers ask for models to be kept out of the ZIP).
`prepare_model.bat` (`python -m ml.h1 reproduce`, `ml/training/reproduce.py`) refits the recorded
production configuration on all 21,455 labelled visits, exactly as the final step above did. It keeps
the file only if its SHA-256 equals the pinned fingerprint, and never overwrites an existing model.
`setup.bat` runs it automatically when the model is missing.

A rebuild has the same vocabularies, IDF weights and coefficients as the production model. Only two
recorded values differ at the byte level: scikit-learn's `_stop_words_id`, a memory address of the
fitting process that is used only for a consistency warning, and the class path the pickle names
(the production file predates the package split and names `ml.h1_model.Predictor`, the same class
re-exported by `ml/h1_model.py`). The rebuild restores both, so the file is byte-identical
(verified: SHA-256 `afd3e980…` on a clean virtual environment) and passes the unchanged integrity check. Rerunning `train()` itself would **not**
reproduce the model: with the current safety rules its threshold search now prefers 0.30 / 0.70.

`prepare_model.bat` also rebuilds `hybrid/heads23.joblib` and `heads27.joblib`
(`ml.experiments.ensemble.checkpoints`), which `evaluate_models.bat` needs for the holdout benchmark.

## Research training

Research candidates (tuned LR, CatBoost, ensemble, transformer, neural red-flag detector) train
with their own batch files (`train_ensemble.bat`, `train_deep_learning.bat`) into separate folders.
They never replace the production model. See [`docs/research/`](../research/).
