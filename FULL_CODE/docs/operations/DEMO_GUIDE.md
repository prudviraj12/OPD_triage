# Demo guide

Audience: the team presenting to judges. All data is fictional. Start with `start.bat`, open
http://127.0.0.1:5173 in Chrome and sign in as the demo nurse. Open a second window at
http://127.0.0.1:5173/patient. Use **Sign in as demo nurse**. The locally generated password is in
`.opd\demo-credentials.txt` (see "Demo accounts" in the root `README.md`).

## Part 1. Core triage (about four minutes)

1. Open Patient check-in and register a fictional arrival. Refresh to show the private receipt.
   Open the nurse queue to find that arrival.
2. In New patient, load **Illustrative emergency**. Show the oxygen reading of 83 % and its
   independent Level 1 alert before saving. Open the assessment, show Emergency/Casualty and
   acknowledge the alert.
3. Load **Multiple red flags** for Level 2, then **Infant fever** and **Pregnancy blood pressure**.
   Inspect the codes and measurement checks. Use the Telugu or Hindi complaint to show that the
   original text is kept.
4. Load **Ambiguous complaint** to show ABSTAIN and the immediate review queue. Use **Unavailable
   vital signs** to show that a missing measurement can still allow an assessment.
5. Register **Routine complaint**, approve the suggestion, then record a reasoned nurse override.
   Show the revision history and queue position. Patient receipts show only the nurse-confirmed
   department.
6. Sign in as `demo.management` and open Model evaluation for the baseline comparison, emergency
   recall and simulated waiting times. Management sees aggregates only.

Say plainly that Model evaluation shows the stored training report
(`reports/evaluation/h1_results.json`, primary 0.8667, written before the multilingual rules). The
current holdout benchmark, 0.9192 with 1 missed emergency, comes from `evaluate_models.bat`. See
[MODEL_EVALUATION.md](../machine_learning/MODEL_EVALUATION.md).

## Part 2. Smart intake (three minutes)

Keep the printed synthetic prescription (`frontend\e2e\fixtures\prescription.png`) ready on screen
or paper. The speech model loads at start-up; wait for the API window to go quiet.

| Time | Do | Say |
|---|---|---|
| 0:00 | Patient window: press **I need help now**. | "A patient who cannot fill a form presses one button. No registration, no AI." |
| 0:10 | Nurse window: the red **EMERGENCY ASSISTANCE REQUESTED** banner appears within 3 s. Patient window changes to **Nurses have received your request**. | "The patient is told 'received' only after a nurse screen actually loaded the request – never a fake success. Pressing again does not create duplicates." |
| 0:25 | Click **Acknowledge**. Patient sees **A nurse is coming to you**. | "Acknowledgement is recorded with the nurse's name and time." |
| 0:35 | Header **Emergency** → tick *Unconscious* → **Send emergency alert** → **Start emergency intake**. Enter age 40 and a complaint, save. | "For an unconscious, unknown patient: a temporary record 'Unidentified EMR-…'. The normal safety rules and model run as usual. It can be merged with the real record later." |
| 1:00 | **New patient** → **Voice intake**. Tick consent, choose English, **Start recording**, say: "Patient is 45 years old, male, diabetic, complaining of stomach pain since yesterday. No chest pain." **Stop**. | "Speech is transcribed on this machine – nothing leaves the hospital, audio is not stored." |
| 1:20 | Show the transcript (editable) and the **Verify extracted details** panel: age, sex, Diabetes, complaint, duration "since yesterday → 24 h, check". "Chest pain – Denied". | "Every value shows where it came from. Nothing is pre-accepted. Negation is understood." |
| 1:35 | Accept age, sex, conditions, complaint; leave duration. **Apply verified details**. | "Only what the nurse accepted reaches the form." |
| 1:45 | **Scan document** → consent → choose the prescription → **Read document**. | "Printed documents are cleaned up – rotation, skew, contrast – before reading." |
| 2:00 | Show original beside text; *Metfornin* flagged "closest known medicine Metformin – confirm"; the age on the paper (52) is a *conflict* with the age already in the form; the BP 150/96 on the paper appears under **Historical measurements – not current, not applied**. | "Uncertain words are highlighted. Old readings are never used as today's vitals. Conflicts are never overwritten silently." |
| 2:15 | Right panel **Next questions**: answer severity with one tap; it moves to the next relevant question. | "Only questions still needed, from fixed templates, in English, Hindi or Telugu." |
| 2:25 | Vital signs → open **Device readings** → **Simulate BP monitor** (marked *Synthetic simulator*) → **Confirm and use**. | "A clearly labelled simulator; real devices would use the same validated interface. No real hardware is claimed." |
| 2:35 | Enter remaining vitals, **Save patient and assess**. | "From here it is the original pipeline: safety rules, the unchanged H1 model, nurse confirmation, queue." |
| 2:50 | Close: | "AI shortens typing, the nurse verifies everything, emergencies never wait for AI. Research prototype – not clinically validated." |

### If something fails during the demo

* Microphone blocked → the screen explains it; use **Manual entry**. (This is a feature: manual
  entry always works.)
* "AI assistant is busy" → wait a few seconds or type.
* Telugu demo: select **తెలుగు Telugu** before recording; automatic detection may choose Hindi.

### Returning patient (optional, 40 s)

**New patient** → **Returning patient** → search by name → pick the ID → enter the wrong date of
birth (refused) → the correct one → summary shows only dated historical conditions, medicines and
allergies; previous vitals, symptoms and priorities are explicitly *not reused* → **Use for this
visit** → accept items in the verify panel.
