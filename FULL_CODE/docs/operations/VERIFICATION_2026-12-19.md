# OPD Triage Assistant verification, 19 December 2026

The running Windows installation used Chrome, PostgreSQL, a GeForce RTX 3050 Laptop GPU, faster-whisper large-v3-turbo and Tesseract. Automated visit creation and changes used separate SQLite databases and fictional patients. PostgreSQL checks covered readiness, sign-in and session persistence. Sign-in writes the normal audit log. No production patient journey was created.

## Results

| Module | Original issue | Fix applied | Test result | Status |
|---|---|---|---|---|
| Whisper setup | Cache-only installer returned success on failure | Fetch incomplete or missing model during setup, check tokenizer and propagate errors | Existing cache validated by setup_intake.bat. Fresh network download not exercised | PARTIAL |
| English voice | Reported unavailable | Added dependency checks, recording errors and cleanup | WebM, WAV-based simulated Chrome mic and real transcription. Age 45 accepted into form | PASS |
| Hindi and Telugu voice | Reported unavailable | Shared recording and model fixes | Staff and patient API returned transcripts, with errors in age wording and Telugu words. Do not rely on automatic age capture | PARTIAL |
| CPU and GPU | GPU failures after load lacked fallback | Retry on CPU in auto mode and separate CUDA packages | English CPU inference, real CUDA transcription and simulated CUDA failure passed | PASS |
| Microphone and camera permissions | Late media grants could leave streams open | Release late streams, explain fallback and stop capture on consent withdrawal | Simulated Chrome microphone and camera, permission denial, manual input and file selection | PASS |
| Physical devices | Original user environment not reproduced | No system permissions changed | Laptop and phone microphone and optical quality need hands-on checks | UNVERIFIED |
| Document scanning | Fixed Windows executable assumption, incomplete setup checks | Discover installation and verify languages, reject unavailable data | Real Tesseract, OpenCV and PyMuPDF on PNG, JPG, JPEG and scanned and digital PDFs | PASS |
| OCR review | Consent could be withdrawn after selection | Clear staged document, guard upload and limit PDF rendering | Synthetic prescription and report, verified medications, historical BP excluded, invalid and blurred files tested | PASS |
| Smart intake | Reported autofill issue | Retained selective nurse approval and exposed unavailable reasons | Only accepted suggestions applied. Unaccepted complaint stayed empty | PASS |
| Landing page and heart | No defect reproduced | No design change | WebGL ready, distinct rendered frames, reduced motion and asset failure fallback | PASS |
| Authentication | Login failure reported | Kept current password and cookie protection | Manual Chrome login and reload on PostgreSQL, role restrictions in isolated browser tests | PASS |
| Registration and nurse dashboard | No defect reproduced | Added complete voice journey test | Dashboard, manual screening and assisted registration persisted | PASS |
| Patient portal | No defect reproduced | No change | Check-in, receipt refresh, session clear, help request, and transcript-only responses in three languages | PASS |
| Multilingual symptom recognition | Relative NLP directory missed project root | Resolve .opd from the project root | Language and symptom tests passed, including Telugu nurse confirmation. Recognition depends on transcript quality | PASS |
| Emergency bypass and acknowledgement | Tied timestamps returned inconsistent newest request | Added descending ID tie-breaker | Forced timestamp collision, receipt isolation, assistance without form and acknowledgement passed | PASS |
| H1 prediction and red flags | No model defect reproduced | No model or rule changes | Official live and batch results agreed for tested inputs. Safety, abstention and escalation tests passed | PASS |
| Department routing and priority queue | No defect reproduced | No change | Recommendation, confirmation, filtering, ordering and override exercised | PASS |
| Patient history and returning registration | No defect reproduced | No change | Identity verification, prior history and selective reuse exercised | PASS |
| Reassessment and consultation | No defect reproduced | Extended journey assertions | Override reason, reassessment, consultation, completion and reload passed | PASS |
| Device simulator | No defect reproduced | No change | Simulated thermometer stayed unapplied until confirmation | PASS |
| Management, analytics and reporting | No defect reproduced | No change | Hospital operations, period change, model evaluation, patient volume and waiting times | PASS |
| Database and API | Concern about session persistence | Preserved origin checks and authentication | PostgreSQL ready and login persisted. Isolated SQLite writes and readback passed | PASS |
| Responsive layout | No defect reproduced | No redesign | Chrome viewport checks at 390 and 800 pixels and desktop navigation | PASS |
| Local HTTPS | Needed secure media verification | Kept relative API paths and exact origin checks | Local TLS simulation with test-key pinning, secure cookie, mic transcription and OCR both HTTP 200 | PASS |
| Microsoft Dev Tunnels | External routing unknown | No public exposure or origin wildcard | Locally mapped test hostname and rejected wrong origin. No live Microsoft relay or remote phone test | PARTIAL |
| Startup and installation | Missing dependencies could go unnoticed | Added startup diagnostics, setup guards and optional CUDA install | start.bat, installed-environment setup_intake.bat, pip check and frontend build passed. Full clean installation not tested | PARTIAL |
| Experimental ensemble | Separate candidate artifact absent | Left training disabled | Three tests skipped. Production H1 was tested independently | UNVERIFIED |

## Evidence

- Backend suite recorded 192 passes and three skips in .opd/check-final.log. One Starlette test-client deprecation warning remains.
- Chrome recorded 23 passes in .opd/check-browser2.log. The assisted journey checked browser errors and server failures. Its assessment, decision and both status requests returned HTTP 200. The browser suite preceded final model-cache and PDF checks. Subsequent backend and TLS tests exercised the final code.
- Frontend recorded 13 passes in .opd/check-ui2.log. The build completed in .opd/check-build2.log with bundle-size and third-party annotation warnings.
- .opd/check-tls-final.log records the simulated HTTPS run. An initial unauthenticated session probe returned the expected 401. The authenticated session returned 200.
- .opd/verified-start.log records the actual local startup and patient voice calls. .opd/check-bat.log records the intake installer using installed dependencies without a package index.
- SHA-256 comparisons matched both ZIPs, submission/H1_predictions.csv, h1.joblib and the other three recorded model files. No commit, push, password reset, training of H1, database cleanup or threshold changes.

## Windows CMD

For a normal start when the existing server is stopped, run

```cmd
cd /d "%USERPROFILE%\Desktop\OPD_triage\FULL_CODE"
call start.bat
```

If the intake dependencies need repair, run the following with the application stopped. The first model download needs internet access.

```cmd
cd /d "%USERPROFILE%\Desktop\OPD_triage\FULL_CODE"
call setup_intake.bat && call start.bat
```

Use http://127.0.0.1:5173/login. For a physical test, use a fictional patient, allow the browser microphone and camera, select the spoken language, review the transcript and compare the captured document with the original before accepting fields. Verify that prior vitals remain historical. For a phone, use the configured exact HTTPS frontend tunnel origin. Keep the backend private.
