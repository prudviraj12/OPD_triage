# OPD Triage Assistant terminology audit

## Scope and decisions

| Screen | Change | What to verify |
| --- | --- | --- |
| Public overview and illustrations | Describe the complaint, warning signs and nurse review. Replace model scores in the illustration with a suggested level. | Example cases remain fictional. The public walkthrough still contains English narrative. |
| Staff sign-in | Remove event branding and repeated instructions. Provide a separate display language choice. | Nurse and management sign-in return to the intended route. |
| Dashboard and navigation | Group waiting patients, open emergency alerts and patient history. Keep operational reports available. | The emergency action remains labelled at mobile widths. |
| New patient and reassessment | Use Patient name, Chief complaint, Vital signs and Save and assess. Collapse practice cases and keep emergency findings visible during scrolling. | Preserve units, age in months, missing values and explicit unavailability. Changing language must retain entered details. |
| Voice and documents | Replace processing times and numerical recognition scores with review prompts. Keep consent, uncertain words, unreadable lines and correction controls. | No proposed value enters the form without review. Prior readings remain separate from current measurements. |
| Returning visits, questions and devices | Keep identity checks, pending questions, device confirmation and stale-reading warnings. Label simulated readings as demo data. | Confirm identity before using previous details. Verify device values individually. Tests use simulated readings. |
| Emergency assistance and alert list | Put immediate assessment first. Separate sending, delivery, acknowledgement and closure. | Acknowledgement does not promise that help is on the way. Failed requests retain the bell or phone instruction. |
| Assessment and decision dialogs | Separate Triage suggestion from Nurse decision. Use Confirm triage, Change triage and Set triage. | Levels 1–5, warning signs, uncertainty and reasons remain visible. With no suggestion the nurse must enter a decision. |
| Patient queue and history | Mark provisional queue levels and distinguish previous suggestions from nurse decisions. | A saved decision, a changed decision and a pending review remain distinguishable. |
| Consultation | Keep Start consultation, Return to waiting and a final confirmation for completing a visit. | A completed visit remains available in patient history. |
| Patient check-in and receipt | Provide translated help and registration actions. Preserve the shared-browser clearing control. | Only show delivery after a nurse screen receives the request. |
| Reports and management | Keep workload and wait times separate from evaluation. Only the management role can open the evaluation screen. | Direct nurse and observer links redirect to the workspace. Aggregate evaluation stays under management. |

## Boundaries

The frontend controls what appears in navigation and which route components render. The existing evaluation API still takes an authenticated account. This UI change does not enforce additional server permissions. The management dashboard uses the existing aggregate report. It does not expose individual patient records or raw per-visit scores to management.

English is the fallback for untranslated labels, technical reports and unknown server messages. The display language is separate from the complaint and recording languages. Preserve patient text, names, clinical evidence, units, identifiers and stored values. Telugu and Hindi copy needs review by bilingual clinical staff before operational use. The application remains a research prototype.

## First-use timing check

Use fictional cases with known readings and a signed-in nurse. Ask first-time users in each language to open New patient, enter the supplied details, record unavailable measurements accurately, and choose Save and assess. Time from opening New patient until the assessment appears. Record time spent obtaining measurements separately. Report completion time, requests for help, incorrect values, skipped warnings and the proportion of safe completions under 60 seconds. Repeat on desktop and mobile. Use a separate emergency case to check immediate response without waiting for form completion. Do not count automated test duration as evidence of nurse performance.

