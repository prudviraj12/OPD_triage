# Testing

Audience: developers and reviewers. All commands run from `FULL_CODE`.

## One command

```bat
run_tests.bat            rem pytest, Vitest, type-checked production build
run_tests.bat --browser  rem the above plus the Playwright browser suite
```

## Test layout

| Folder | Tests | Covers |
|---|---:|---|
| `tests/safety/` | 49 | Vital boundaries, raw-value preservation, critical precedence, multilingual red flags, benign lookalikes, negation |
| `tests/machine_learning/` | 46 | Official data integrity, all 30 codes covered, live and batch pipeline parity, fingerprint refusal, submission validation, two-doctor scheduling, research candidates (controlled, deep learning, ensemble), legacy dataset pipeline |
| `tests/integration/` | 90 | API workflows: authentication and roles, registration, assessment, override, reassessment, queue, alerts, patient portal, emergency requests, smart intake, returning patients, devices, voice, OCR |
| `tests/conftest.py` | | Temporary SQLite database, fictional users, test client |
| `tests/fixtures/` | | Synthetic audio clips and generated documents |
| `frontend/src/**/*.test.tsx` | 13 | Vitest + Testing Library: shared UI and the smart-intake panel |
| `frontend/e2e/*.spec.ts` | 21 | Playwright in Chrome against a temporary API (`scripts.testing.e2e_api`, port 8001) and Vite (port 5174) |

Counts are pytest test items (parametrised cases counted separately) as collected on December 19,
2026.

## Commands

```bat
rem Backend, fast (no real speech or OCR models)
..\.venv\Scripts\python.exe -m pytest -q -m "not real_ai"

rem Backend, everything (needs setup_intake.bat)
set PYTHONIOENCODING=utf-8
..\.venv\Scripts\python.exe -m pytest -q

rem One area
..\.venv\Scripts\python.exe -m pytest -q tests\safety

rem Frontend
npm --prefix frontend test
npm --prefix frontend run build

rem Browser suite only
cd frontend
npx playwright test
cd ..
```

The `real_ai` marker (`pytest.ini`) selects tests that run faster-whisper or Tesseract. They are
skipped when those optional models are missing.

## Latest results

Run on December 19, 2026, on the development laptop, after the repository restructuring:

| Suite | Result |
|---|---|
| pytest | 182 passed, 3 skipped (`test_ensemble` needs `train_ensemble.bat` checkpoints) |
| Vitest | 13 passed |
| `tsc -b` and Vite build | passed |
| Playwright | 21 passed |
| `evaluate_models.bat` | primary 0.9192, 84 / 85 emergencies, exit 0 |
| `validate_submission.bat` | "Validated 8872 unique test visits.", exit 0 |

The same counts were recorded before the restructuring.

## What the tests do not cover

- Accuracy on real (non-synthetic) patients, real speech or real handwritten documents.
- Timed nurse usability. The 60-second intake target is unverified.
- Physical medical devices. Only the synthetic simulator is tested.
- Load beyond a single laptop.
