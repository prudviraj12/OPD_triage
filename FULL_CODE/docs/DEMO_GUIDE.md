# Smart intake – three-minute judge demo

All data is fictional. Before the demo: run `start.bat`, open http://127.0.0.1:5173 in Chrome,
sign in as the demo nurse, and open a second window (or phone) at http://127.0.0.1:5173/patient.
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

## If something fails during the demo

* Microphone blocked → the screen explains it; use **Manual entry**. (This is a feature: manual
  entry always works.)
* "AI assistant is busy" → wait a few seconds or type.
* Telugu demo: select **తెలుగు Telugu** before recording; automatic detection may choose Hindi.

## Returning patient (optional, 40 s)

**New patient** → **Returning patient** → search by name → pick the ID → enter the wrong date of
birth (refused) → the correct one → summary shows only dated historical conditions, medicines and
allergies; previous vitals, symptoms and priorities are explicitly *not reused* → **Use for this
visit** → accept items in the verify panel.
