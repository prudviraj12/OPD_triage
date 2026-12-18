# Restructuring progress

Single progress record for the repository restructuring. Resume from the first unchecked stage.

## Ground rules

- Work only in this repository. Never in `OPD_triage_backup`.
- No commit, push, reset, branch switch or stash until the team approves.
- Plain `mv` is used for moves so the Git index is untouched. Git detects the renames at commit time.
- Never retrain or overwrite anything in `FULL_CODE/ml/saved_models/`.
- Model weights, thresholds, safety rules, abstention policy, the official evaluator, the dataset and the prediction schema are not changed.
- The uncommitted multilingual-negation fix in the rule layer (present before this work) is preserved.

## Baseline (before any move, 2026-12-19)

| Check | Result |
|---|---|
| `pytest` | 182 passed, 3 skipped (ensemble checkpoints not trained) |
| `npm test` (Vitest) | 13 passed |
| `npm run build` (tsc + Vite) | passed |
| Playwright browser suite | 21 passed |
| `h1.joblib` SHA-256 | `afd3e9803936dc801c8febfa0e6d2ad0e7bc7288eb01c8ac82187be7022933bf` |
| Hidden-test predictions SHA-256 | `d22221fdb882093c3a42f0460cf026697076411a6f79b717da414a0f8f7414b8` (identical to `submission/H1_predictions.csv`) |
| Holdout predictions SHA-256 | `ac5dc807c48df596b0de7ef797f32cd56d122d6859286f3d8b6d11f1240b7381` |
| Holdout primary score | 0.919181, recall 0.988235, 1 missed emergency |
| PostgreSQL | Alembic `0004`, 14 tables, row counts and per-table data hashes recorded |

Fingerprint scripts live outside the repository (session scratchpad) and write only to temporary directories.

## Audit findings that shape the plan

1. Saved models unpickle `ml.h1_model.Predictor` and `ml.controlled_flags.Detector`. Both import paths must remain valid.
2. `ml.h1 evaluate` (the official holdout benchmark) imports `ml.ensemble.checkpoints.data/split` and `ml.emergency_study.metrics`. These shared helpers move into the active pipeline; the experiments import them from there.
3. The frontend imports `backend/app/services/triage_labels.json` directly.
4. `workspace.py` (Management → Model evaluation) reads `h1_results.json` and `h1_simulation.json` from `ml/`.
5. `package_h1.py` requires `FULL_CODE/setup.bat` and `submission/H1_predictions.csv` and only archives `.gitignore`, `README.md`, `LICENSE`, `submission/`, `FULL_CODE/`.
6. The notebook resolves paths relative to `notebooks/` and loads `ml/saved_models/hybrid/heads27.joblib`; both stay in place.
7. The live database is the project PostgreSQL in `.opd/pgdata` (port 55432). `.opd/demo.sqlite3` is an empty fallback.
8. Tracked generated files: `ml/.ipynb_checkpoints/`, `notebooks/.ipynb_checkpoints/`, `frontend/tsconfig.tsbuildinfo`.

## File-movement plan

### Machine learning (`FULL_CODE/ml`)

| From | To |
|---|---|
| `h1_data.py` | `data_processing/official_data.py` |
| `ensemble/checkpoints.py` `data()`, `split()` | `data_processing/splits.py` |
| `h1_rules.py` `RANGES`, `clean` | `safety/vital_validation.py` |
| `h1_rules.py` `normal`, `PATTERNS`, negation, `present` | `safety/red_flags.py` |
| `h1_rules.py` `rules` | `safety/escalation_rules.py` |
| `h1_rules.py` `EMPTY`, `review_reason` | `safety/abstention.py` |
| `h1_model.py` `features` | `features/feature_engineering.py` |
| `h1_model.py` `linear`, `Predictor` | `models/predictor.py` |
| `h1_model.py` `ORIGINAL_LR_SHA256`, `load_original_lr` | `inference/model_loader.py` |
| `h1_model.py` `decide`; `h1.py` `predict` | `inference/predictor.py` |
| `h1.py` `module`, `score`; `emergency_study.py` `metrics` | `evaluation/metrics.py` |
| `h1.py` `baseline`, `evaluate_original` | `evaluation/evaluate.py` |
| `h1.py` `validate` | `evaluation/submission.py` |
| `h1.py` `train` | `training/train.py` |
| `h1_queue.py` | `../simulation/doctor_scheduling.py` (`schedule`) and `../simulation/wait_time_analysis.py` (`compare`, `simulate`) |
| `controlled_experiment.py`, `controlled_flags.py` | `experiments/controlled/` |
| `emergency_study.py`, `diagnose_h1_regression.py` | `experiments/emergency_study/` |
| `deep_learning/`, `ensemble/` | `experiments/deep_learning/`, `experiments/ensemble/` |
| `data.py`, `generate.py`, `train.py`, `evaluate.py`, `legacy_rules.py`, `legacy_assessment.py` | `legacy/` |

Compatibility modules kept at the old paths: `ml/h1.py` (CLI), `ml/h1_data.py`, `ml/h1_model.py`, `ml/h1_rules.py`, `ml/h1_queue.py`, `ml/controlled_flags.py`.

### Reports

| From | To |
|---|---|
| `ml/h1_results.json` | `reports/evaluation/h1_results.json` |
| `ml/h1_simulation.json` | `reports/simulation/h1_simulation.json` |
| `ml/h1_latency.json` | `reports/performance/h1_latency.json` |
| Other `ml/*_results.json`, `model_comparison.*`, `deep_learning_curves.png`, `MODEL_COMPARISON.md` | `reports/experiments/` |
| `ml/*.md` research write-ups, `ml/ensemble/*.md` | `docs/research/` |

### Backend (`FULL_CODE/backend/app`)

| From | To |
|---|---|
| `config.py` | `core/config.py` |
| `routes/auth.py` password hasher, cookie serializer | `core/security.py` |
| Exception handlers in `main.py` | `core/exceptions.py` |
| Origin and cache middleware in `main.py` | `middleware/request_protection.py` |
| `services/ai_runtime.py` | `core/ai_runtime.py` |
| `database.py` | `database/base.py`, `database/connection.py`, `database/session.py` (package keeps the old import path) |
| `models.py` | `models/` package split by domain (package keeps the old import path) |
| `schemas.py`, `intake_schemas/` | `schemas/` package split by domain |
| `routes/` | `api/routes/`; auth dependencies to `api/dependencies.py` |
| `safety/engine.py`, `safety/demo_rules.json` | `services/assessments/safety_rules.py`, `services/assessments/demo_rules.json` |
| `services/assessment.py`, `catalog.py`, `language.py`, `triage_labels.json` | `services/assessments/` |
| `services/visits.py`, `identity.py` | `services/patients/` |
| `services/reporting.py` | `services/reporting/reporting.py` |

### Frontend (`FULL_CODE/frontend`)

| From | To |
|---|---|
| `src/App.tsx`, `src/Workspace.tsx`, `src/language.tsx` | `src/app/` |
| `src/api.ts` | `src/services/api.ts` |
| `src/types.ts` | `src/types/index.ts` |
| `src/terms.ts`, `src/warnings.ts` | `src/constants/` |
| `src/styles.css`, `features/features.css`, `pages/portals.css` | `src/styles/` |
| `components/Shell.tsx`, `Brand.tsx` | `components/layout/` |
| `components/ui.tsx`, `ui.test.tsx` | `components/common/` |
| `components/QueueTable.tsx` | `features/queue/` |
| `pages/Landing.tsx`, `HeartScene.tsx`, `CareAtlas.tsx`, `landing.css` | `pages/landing/` |
| `pages/Patient.tsx` | `pages/patient/` |
| `pages/Dashboard`, `Intake`, `Assessment`, `Queue`, `History`, `Alerts` | `pages/nurse/` |
| `pages/Management.tsx`, `Analytics.tsx` | `pages/management/` |
| `pages/Login.tsx` | `features/authentication/` |
| `features/smartIntake.test.tsx` | `features/smart-intake/` |
| `public/heart.glb` | `public/models/` |
| `public/anatomy.webp`, `public/previews/` | `public/images/` |
| `public/mark.svg` | `public/icons/` |

### Tests, scripts, requirements, documentation

| From | To |
|---|---|
| ML test files | `tests/machine_learning/` |
| API and workflow test files | `tests/integration/` |
| `scripts/bootstrap.py`, `setup_intake.py`, `download_nlp.py` | `scripts/setup/` |
| `scripts/start.py` | `scripts/deployment/` |
| `scripts/browser_tests.py`, `e2e_api.py`, `make_voice_fixtures.py` | `scripts/testing/` |
| `scripts/benchmark_h1.py`, `benchmark_intake.py`, `publish_emergency_study.py` | `scripts/evaluation/` |
| `scripts/package_h1.py` | `scripts/submission/` |
| `requirements*.txt` | `requirements/` (`requirements.txt` stays as a one-line pointer) |
| `H1_PROGRESS.md`, `SMART_INTAKE_PROGRESS.md`, `UI_PROGRESS.md`, `docs/NURSE_UX_AUDIT.md` | `docs/development_history/` |

## Stages

- [x] 0. Audit and baselines
- [x] 1. Machine learning, simulation and reports (verified: 182 passed, fingerprints identical, evaluate and validate commands unchanged)
- [x] 2. Backend (verified: 182 passed, OpenAPI and middleware identical to HEAD, ORM DDL identical, `alembic check` clean, PostgreSQL fingerprint identical)
- [x] 3. Tests, scripts and requirements (verified: 182 passed = 90 integration + 46 machine_learning + 49 safety, 3 skipped; every script module imports; evaluate_models.bat primary 0.9192 and 84/85; validate_submission.bat 8872 visits; no report files rewritten; pip resolves `requirements.txt` → `requirements/base.txt`). Progress logs moved to `docs/development_history/`.
- [x] 4. Frontend (verified: `tsc -b` clean; Vite build has the same chunk set and byte-identical CSS (Tailwind, portals, landing) to the pre-move build; Vitest 13 passed; Playwright 21 passed; e2e asset matchers unchanged because file names were kept)
- [x] 5. Documentation (docs regrouped into problem_statement/, architecture/, database/, machine_learning/, features/, operations/; 13 new documents with Mermaid diagrams; SETUP_GUIDE → operations/INSTALLATION, EMERGENCY_TUNNEL → operations/DEPLOYMENT, DEMO_GUIDE → operations/, SMART_INTAKE → features/, AI_ARCHITECTURE → architecture/; stale commands and links fixed; every relative link resolves)
- [x] 6. Cleanup and final verification (see below). Isolated packaging run not performed: the throw-away clone and commit was declined in this session; replaced by a read-only check of the files a commit would contain

## Final verification (2026-12-19)

| Check | Result |
|---|---|
| `h1.joblib` SHA-256 and all saved artifacts | identical to baseline |
| Hidden-test and holdout prediction hashes | identical; hidden predictions equal `submission/H1_predictions.csv` |
| Holdout benchmark (`evaluate_models.bat`) | primary 0.919181, 84/85, 1 missed |
| PostgreSQL fingerprint (schema, row counts, data hashes) | identical |
| `alembic heads` / `current` / `check` | 0004 / 0004 / no new operations |
| pytest | 182 passed, 3 skipped (ensemble checkpoints) |
| Vitest / tsc + build / Playwright | 13 passed / passed / 21 passed |
| `run_tests.bat --browser` | all suites pass, then exit 1 from a pre-existing Windows temp-file cleanup race in `scripts/testing/browser_tests.py` (same leftover folder dated 2026-12-12) |
| `generate_submission.bat`, `simulate_queue.bat` | outputs byte-identical to the stored files |
| `validate_submission.bat` | 8872 visits validated |
| Backend start with real `.env` | health `ready` on PostgreSQL, 401 without session, 46 paths |
| Commit contents (read-only check) | 501 files; required paths present; no `.env`, weights, databases or logs |

## Cleanup

- `.gitignore`: `**/models/` was hiding the new `backend/app/models/`, `ml/models/` and `frontend/public/models/` packages; re-included them explicitly. Added `.ruff_cache/`, `.ipynb_checkpoints/`, `*.tsbuildinfo`.
- Removed `__pycache__/`, `.pytest_cache/`, `.ruff_cache/` and two empty `.ipynb_checkpoints/` folders.
- Still tracked and generated (untrack at commit time, files stay on disk): `git rm --cached FULL_CODE/frontend/tsconfig.tsbuildinfo FULL_CODE/ml/.ipynb_checkpoints/emergency_study_results-checkpoint.json FULL_CODE/notebooks/.ipynb_checkpoints/basic_ml-checkpoint.ipynb`. The ML checkpoint is identical to `reports/experiments/emergency_study_results.json`; the notebook checkpoint differs from `basic_ml.ipynb`, so keep the file on disk.
- Left in place (ignored, team decision): `frontend/*.log` build logs and `.opd/tmpucsh76ou` from 2026-12-12.
