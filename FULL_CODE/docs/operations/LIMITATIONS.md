# Limitations

Audience: judges and anyone considering further use. This is a hackathon research prototype built
on synthetic data. **It is not clinically validated and must not be used for real patients.**

## Clinical and evaluation

| Limitation | Detail |
|---|---|
| Synthetic data only | Trained and evaluated on the organisers' synthetic TalentAP H1 visits. Real-world performance is unknown |
| One missed emergency on the holdout | OPD-DRWUF9BB ("BP very high x 1d + pain in head", no BP recorded) was predicted Level 5. A near-identical training complaint is Level 4 |
| Holdout not fully blind | The eight earlier holdout misses guided which multilingual phrases were examined. The rules were then checked only on training-period visits |
| Hidden-test accuracy unknown | The organisers hold the labels |
| Stored report is stale | `reports/evaluation/h1_results.json` (0.8667, 8 missed) predates the multilingual rules and is what Management → Model evaluation shows. `evaluate_models.bat` gives the current 0.9192. Regenerating the file needs `train()`, which overwrites the production model |
| Latency figures differ | The README and `reports/performance/h1_latency.json` quote two different single-machine runs |
| Rare codes and languages | Recall for rare red-flag codes, and for transliterated languages other than those seen in training, is unverified. The package has no per-language labels |
| Abstention rate | 5.43 % of holdout visits go to nurse review, including 81 assessable ones (scorer cost 1.5 each) |
| Some liblinear fits hit the iteration limit | Accepted during training |
| Notebook diverges | Cell 33 of `notebooks/OPD_Triage_Model.ipynb` copies an older version of the red-flag patterns, before the multilingual and negation rules. The application uses `ml/safety/` |

## Workflow and usability

| Limitation | Detail |
|---|---|
| 60-second target unverified | No timed usability study with nurses has been done |
| Emergency delivery by polling | Nurse screens poll every 3 seconds. A nurse screen must be open |
| Rate limits in memory | Per API process. They reset on restart and can be shared behind a proxy |
| No doctor portal | Consultations continue through the existing clinical workflow |
| Single machine | No high availability, no backups, no multi-site deployment |

## Smart intake

| Limitation | Detail |
|---|---|
| Speech languages | English, Hindi and Telugu only. Automatic detection often labels Telugu as Hindi |
| Speech accuracy not measured | Tests use synthetic text-to-speech clips. Word error rate on real speech is unknown |
| Spoken numbers | Can be mis-heard (for example "साट" for "साठ"). They are flagged for review |
| OCR | Printed text only. Handwriting is reported as low confidence |
| Dictionaries | Medicine and condition lists are limited. Unknown names are flagged, never corrected |
| Identity fallback | Without a recorded date of birth, verification falls back to a full-name match (shown as weaker) |
| Devices | Only a labelled synthetic simulator exists. No physical device has been connected or tested |
| Browser permissions | Microphone and camera need `localhost` or HTTPS |

## Security and operations

| Limitation | Detail |
|---|---|
| Demo accounts | Shared fictional accounts with a documented password. Disable with `OPD_DEMO_ENABLED=0` for anything beyond a demo |
| Pickle loading | Models are joblib pickles. Only the SHA-pinned file is loaded. Never load untrusted model files |
| Development server | `start.bat` serves the UI through the Vite development server on loopback |
| Participant guidelines | The separate Participant Coding Guidelines were unavailable. Final team-ID confirmation and review against those guidelines remain outstanding |
