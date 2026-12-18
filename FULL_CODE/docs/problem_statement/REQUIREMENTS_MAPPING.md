# HC-01 requirements mapping

Audience: judges and reviewers. This maps each item of the Zenith 2K26 problem statement HC-01
(TalentAP H1 OPD Triage Assistant) to the code that implements it, the tests that check it, and an
honest status.

**Status labels**

- **Implemented and verified**: code exists and an automated test or a recorded run checks the behaviour.
- **Implemented but unverified**: code exists but nothing measures whether it meets the goal.
- **Partially implemented**: part of the requirement is met.
- **Missing** / **Future scope**: not built.

A file or endpoint existing is not enough for "verified".

## Official core requirements

| # | Requirement | Implementation | Verification | Status |
|---|---|---|---|---|
| 1 | Five-level triage classification | `ml/models/predictor.py` level head; `ml/inference/predictor.decide` | Holdout exact-level accuracy 95.51 % (non-abstained); `test_shared_live_and_batch_pipeline` | Implemented and verified |
| 2 | Department recommendation | Department head + routing in `decide` (Emergency/Casualty for Level 1–2, Paediatrics under 12) | Holdout department accuracy 97.32 %; `validate_submission.bat` routing check | Implemented and verified |
| 3 | Emergency risk detection | Binary emergency head, threshold 0.12; rule evidence | Holdout recall 98.82 % (84 / 85) | Implemented and verified |
| 4 | Red-flag symptom detection | `ml/safety/red_flags.py` (29 pattern families), context rules in `escalation_rules.py`, red-flag heads (threshold 0.40) | Micro-F1 0.777 on holdout; `test_official_integrity_and_code_coverage` (all 30 codes); `test_multilingual_red_flags_*` | Implemented and verified |
| 5 | Asymmetric safety cost evaluation | `ml/evaluation/metrics.py` runs the organisers' `evaluate.py` unchanged (missed emergency 20, under-triage 2/level, over-triage 1/level, abstain 1.5) | `evaluate_models.bat` prints all cost components | Implemented and verified |
| 6 | Mandatory hard-coded escalation rules | `ml/safety/escalation_rules.rules`, applied before the model; critical evidence returns without the model | `test_exact_vital_boundaries`, `test_critical_precedence_and_multilabel`, `test_illustrative_emergency_precedes_nlp_and_models`, `test_unavailable_classifier_still_checks_emergencies` | Implemented and verified |
| 7 | Emergency recall reporting | `evaluate_models.bat`; `reports/evaluation/h1_results.json`; Management → Model evaluation | Recorded runs | Implemented and verified. The stored report predates the multilingual rules, see [LIMITATIONS](../operations/LIMITATIONS.md) |
| 8 | Appropriate abstention | `ml/safety/abstention.review_reason`; model-unavailable fallback | All 43 unassessable holdout visits abstained; `test_insufficient_information_and_child_coverage`, `test_conflicting_blood_pressure_routes_to_review`, Playwright "no suggestion requires a nurse decision" | Implemented and verified |
| 9 | Missing vital handling | `vital_validation.clean` marks `missing`; features encode missingness; missing optional vitals never force abstention | `test_missing_vital_remains_optional_and_unavailable`; Playwright "unavailable measurements" | Implemented and verified |
| 10 | Invalid vital handling | Range checks, °F to °C conversion, BP pairing; `invalid` and `suspicious` go to review; raw kept | `test_clean_preserves_raw`, `test_invalid_measurements_and_validation_details` | Implemented and verified |
| 11 | Multilingual complaint processing | Unicode NFKC normalisation; character n-grams on the original text; multilingual red-flag phrases; original stored verbatim | `test_multilingual_original_and_nurse_confirmation`, `test_multilingual_red_flags_force_emergency`; holdout Devanagari cohort in the stored report | Implemented and verified on the official data. Per-language accuracy is unverified because the package has no language labels |
| 12 | Transliteration handling | Character n-grams learn romanised Hindi/Telugu/Marathi forms; red-flag patterns include transliterations ("seene mein dard", "gunde noppi") | `test_negation_and_transliterated_complaints` | Partially implemented. Works for phrasings seen in training; unseen transliterations are a stated limitation |
| 13 | Intake-only prediction | `features/feature_engineering.py` uses only intake columns; visit ID, timing and labels excluded | Code inspection: `features()` reads only the intake columns and `decide()` passes nothing else. Label joins are guarded by `test_label_join_rejects_corrupt_inputs` | Implemented and verified (by inspection) |
| 14 | No dependence on labs, ECG or imaging | No such inputs exist in `INPUT` (`ml/data_processing/official_data.py`) or in the intake form | Code inspection of `INPUT` and `IntakeInput` | Implemented and verified (by inspection) |
| 15 | Nurse workflow within 60 seconds | Single-screen intake, fictional presets, one-click approve, smart intake to cut typing; model latency 4–6 ms warm | Machine latency measured (`benchmark_h1.py`). **No timed nurse study** | Implemented but unverified |
| 16 | Official submission format and validation | `ml/inference/predictor.predict`; `ml/evaluation/submission.validate` uses the organisers' loader | `validate_submission.bat`: "Validated 8872 unique test visits."; `test_submission_rejects_format_errors` | Implemented and verified |

## Stretch goal

| # | Requirement | Implementation | Verification | Status |
|---|---|---|---|---|
| 17 | FCFS simulation | `simulation/doctor_scheduling.schedule(priority=False)` | `test_two_doctors_and_fifo_ties`; `reports/simulation/h1_simulation.json` | Implemented and verified |
| 18 | Priority scheduling simulation | `schedule(priority=True)`, ABSTAIN as Level 2 | Same report | Implemented and verified |
| 19 | Waiting-time reduction from the arrival log | `simulation/wait_time_analysis.compare/simulate` on the official arrival log | Holdout emergency mean wait 14.21 → 0.89 min (−93.7 %) | Implemented and verified (simulation only) |
| 20 | Two-doctor scheduling | Two non-preemptive doctors from 08:00 | `test_two_doctors_and_fifo_ties` | Implemented and verified |

See [QUEUE_SIMULATION.md](../features/QUEUE_SIMULATION.md).

## Additional project features (beyond HC-01)

| # | Feature | Implementation | Verification | Status |
|---|---|---|---|---|
| 21 | Voice recognition | `backend/app/services/speech/`, `features/voice/` | 18 tests in `test_voice.py` (5 with the real model on synthetic clips); Playwright fake-microphone test | Implemented and verified on synthetic audio. Real-speech accuracy unmeasured |
| 22 | OCR document extraction | `services/ocr/`, `features/ocr/` | 10 tests in `test_ocr.py`; Playwright real-OCR test | Implemented and verified on printed synthetic documents. Handwriting unsupported |
| 23 | Intelligent form autofill | `services/intake/` (extraction, field mapper, conflict resolver), verify panel | 19 tests in `test_smart_intake.py` | Implemented and verified |
| 24 | Emergency quick registration | `services/emergency/quick_registration.py`, `api/routes/emergency.py` | 13 tests in `test_emergency_registration.py`; Playwright emergency tests | Implemented and verified |
| 25 | Returning patient management | `services/patients/identity.py`, `api/routes/returning.py` | 7 tests in `test_patient_autofill.py`; Playwright returning-patient test | Implemented and verified |
| 26 | Patient history | `GET /api/patients/{code}`, visit revisions | `test_reassessment_history_and_returning_visit` | Implemented and verified |
| 27 | Nurse verification and overrides | `nurse_decisions` with reason; per-field accept/edit/reject | `test_alert_acknowledgement_override_and_audit`; Playwright override test | Implemented and verified |
| 28 | Smart follow-up questions | `services/intake/question_engine.py`, templates in English/Hindi/Telugu | `test_questions_skip_answered_and_irrelevant`, `test_questions_never_delay_emergency` | Implemented and verified |
| 29 | Patient queue management | `GET /api/queue` ordered by confirmed priority then arrival; status changes | `test_clinical_priority_and_arrival_queue_order` | Implemented and verified |
| 30 | Department routing | `decide` routing; nurse can change department | `test_registration_prediction_approval_and_consultation` | Implemented and verified |
| 31 | Management analytics | `services/reporting/reporting.py`, `pages/management/` | `test_management_receives_aggregates_and_cannot_open_clinical_records`; Playwright management test | Implemented and verified |
| 32 | Authentication and role-based access | `core/security.py`, `api/dependencies.py`, Argon2, signed cookies, origin check | `test_staff_authentication_authorisation_and_origin`; role tests in every integration file | Implemented and verified |
| 33 | Medical device integration or simulation | `services/devices/`, synthetic simulator | 4 tests in `test_devices.py`; Playwright device test | Partially implemented: simulator verified, no physical device |
| 34 | Audit logging | `audit_logs` via `services/patients/visits.audit` | `test_alert_acknowledgement_override_and_audit`; `test_provenance_recorded_without_values` | Implemented and verified |
| 35 | Patient portal | `pages/patient/`, `api/routes/patient.py` | `test_patient_receipt_is_private_and_follows_nurse_review`; Playwright check-in test | Implemented and verified |

## Summary

| Group | Verified | Unverified | Partial | Missing |
|---|---:|---:|---:|---:|
| Core (1–16) | 14 | 1 (#15) | 1 (#12) | 0 |
| Stretch (17–20) | 4 | 0 | 0 | 0 |
| Additional (21–35) | 14 | 0 | 1 (#33) | 0 |

Future scope: a timed nurse usability study, real-speech and handwriting evaluation, push delivery
for emergency alerts, a doctor portal, and physical device integration.
