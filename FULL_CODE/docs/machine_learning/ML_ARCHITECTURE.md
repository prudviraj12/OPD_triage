# Machine learning architecture

Audience: judges and developers. This describes the **active** prediction pipeline, the one used by
the nurse workspace, the API and the hidden-test submission. Research candidates are described
separately in [`docs/research/`](../research/).

## Package layout (`FULL_CODE/ml`)

| Package | Module | Contents |
|---|---|---|
| `data_processing` | `official_data.py` | Official package paths, schema constants (`INPUT`, `OUTPUT`), preparation, label joins, report locations |
| | `splits.py` | Chronological split helpers shared by evaluation and experiments |
| `features` | `feature_engineering.py` | `features(row, audit)`: complaint text plus structured attributes |
| `models` | `predictor.py` | `Predictor`: one sparse feature space, four classifier heads |
| `safety` | `vital_validation.py`, `red_flags.py`, `escalation_rules.py`, `abstention.py` | Deterministic rules. See [SAFETY_ENGINE.md](SAFETY_ENGINE.md) |
| `inference` | `predictor.py` | `decide()`, the single decision policy; `predict()` for batch CSV |
| | `model_loader.py` | `load_original_lr()`, which refuses any artifact whose SHA-256 differs from the pinned fingerprint |
| `evaluation` | `metrics.py`, `evaluate.py`, `submission.py` | Official scorer wrapper, holdout benchmark, submission validation |
| `training` | `train.py` | Threshold selection and full refit. **Overwrites the production artifact; not to be run** |
| `experiments` | `controlled/`, `emergency_study/`, `deep_learning/`, `ensemble/` | Research only, never loaded by the application |
| `legacy` | | The first prototype pipeline, kept for its tests and history |
| `h1.py` | | Command-line entry point used by the batch files (`prepare`, `baseline`, `train`, `evaluate`, `predict`, `validate`, `simulate`) |
| `h1_data.py`, `h1_model.py`, `h1_rules.py`, `h1_queue.py`, `controlled_flags.py` | | Compatibility modules that re-export the new locations. Saved joblib files unpickle `ml.h1_model.Predictor` and `ml.controlled_flags.Detector`, so these paths must stay |

## Pipeline

```mermaid
flowchart LR
    IN[Intake row<br/>15 official input columns] --> CL[vital_validation.clean<br/>raw, value, status per vital]
    CL --> RU[escalation_rules.rules]
    RU --> C{critical evidence<br/>level ≤ 2?}
    C -- yes --> OUT1[Level 1-2<br/>Emergency/Casualty<br/>source emergency_rules]
    C -- no --> AB{abstention<br/>review_reason?}
    AB -- yes --> OUT2[ABSTAIN<br/>nurse review now]
    AB -- no --> FE[feature_engineering.features]
    FE --> VX[char TF-IDF 2-5 ×3<br/>word TF-IDF 1-2 ×2<br/>DictVectorizer ×0.6]
    VX --> H1[level head<br/>5 classes]
    VX --> H2[department head]
    VX --> H3[emergency head<br/>binary]
    VX --> H4[red-flag heads<br/>one-vs-rest, balanced]
    H1 & H2 & H3 & H4 --> POL[Policy<br/>level = min of model, rule floor,<br/>2 if risk ≥ 0.12 or any flag ≥ 0.40]
    POL --> RT[Routing<br/>Level ≤ 2 to Emergency/Casualty<br/>under 12 to Paediatrics]
    RT --> OUT3[level, department,<br/>red flags, confidence]
```

### Features (`features/feature_engineering.py`)

- **Text**: the normalised chief complaint followed by `conditions` and the normalised known
  conditions and current medications. Normalisation (`red_flags.normal`) applies Unicode NFKC,
  case folding and trimming. No translation is used. The character n-grams learn
  directly from the organisers' multilingual and transliterated complaints.
- **Structured**: age (scaled, 5-year band, child flag), sex, pregnancy, arrival mode, age in
  months when given, and for each vital its cleaning status, scaled value and band.
- **Excluded**: visit ID, arrival time, consultation timing, labels and anything from future visits.

### Model (`models/predictor.py`)

`Predictor` is scikit-learn only. All four heads are `LogisticRegression(C=9, solver="liblinear",
dual=True, random_state=42)`, wrapped one-vs-rest where needed. The red-flag heads use
`class_weight="balanced"`. The saved model uses emergency threshold **0.12** and red-flag threshold
**0.40**, selected on the August 23–26 development window (see [MODEL_TRAINING.md](MODEL_TRAINING.md)).

### Saved artifacts (`ml/saved_models/`, not in Git; rebuilt by `prepare_model.bat`)

| File | Role | Used by |
|---|---|---|
| `h1.joblib` | **Production model**, fitted on all 21,455 labelled visits. SHA-256 `afd3e980…22933bf` | Nurse workspace, API, `generate_submission.bat` |
| `h1-incumbent-afd3e9803936.joblib` | Byte-identical backup of the production model (team machine only) | Restore only |
| `hybrid/heads27.joblib` | Historical fit on visits before August 27, same architecture | `evaluate_models.bat` holdout benchmark |
| `controlled/`, `models.joblib` | Research and legacy artifacts | Experiments and legacy tests |

`ModelStore` (`backend/app/services/assessments/assessment.py`) loads `h1.joblib` through
`load_original_lr`, which checks the SHA-256. If the file is missing or altered, the API keeps
working. Rule-based emergencies are still detected, and every other visit goes to nurse review
(`test_unrecognized_model_is_unavailable`, `test_unavailable_classifier_still_checks_emergencies`).

## One decision function

```mermaid
flowchart LR
    W[Nurse workspace<br/>POST /patients, /assess] --> A[services/assessments/assessment.assess]
    J[POST /intake/h1-assessment] --> A
    A --> D[ml.inference.predictor.decide]
    B[generate_submission.bat<br/>ml.h1 predict] --> P[ml.inference.predictor.predict] --> D
```

`test_shared_live_and_batch_pipeline` and `test_original_lr_live_and_batch` check that live and
batch predictions agree.

## Notebook

`notebooks/OPD_Triage_Model.ipynb` walks through the data, features and model for readers. Its
cell 33 holds a verbatim copy of an **older** version of the red-flag patterns, from before the
multilingual and negation rules were added. The application and the submission use `ml/safety/`,
not the notebook. See [LIMITATIONS.md](../operations/LIMITATIONS.md).
