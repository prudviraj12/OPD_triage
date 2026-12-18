# Safety engine

Audience: judges, clinical reviewers and developers. The safety engine is deterministic Python in
`FULL_CODE/ml/safety/`. It runs **before** the model on every visit. A rule can raise a priority but
the model can never lower one. The thresholds and rules here are taken from the organisers' H1
primer and from labelled training visits. They are not clinically validated.

## Order of operations (`ml/inference/predictor.decide`)

```mermaid
flowchart TD
    A[row] --> B[1. vital_validation.clean]
    B --> C[2. escalation_rules.rules<br/>evidence list with levels 1-4]
    C --> D{most urgent evidence ≤ 2?}
    D -- yes --> E[Return Level 1 or 2,<br/>Emergency/Casualty.<br/>The model is not consulted]
    D -- no --> F[3. abstention.review_reason]
    F -- reason --> G[ABSTAIN, nurse review now]
    F -- none --> H[4. model heads]
    H --> I[level = min of model level, evidence floor,<br/>and 2 when emergency risk ≥ 0.12 or any red flag ≥ 0.40]
    I --> J[Explain any change:<br/>'Priority changed from X to Y by the safety policy']
```

## 1. Measurement validation (`vital_validation.py`)

| Vital | Accepted range |
|---|---|
| Systolic and diastolic BP | 20–260 mmHg |
| Pulse | 25–250 /min |
| Temperature | 30–45 °C. Values 86–113 are treated as °F and converted (status `converted`) |
| SpO₂ | 50–100 % |

- A value outside its range becomes `invalid` and is not used. A BP of 0 counts as `missing`.
- BP needs a usable pair. If one side is missing, or systolic ≤ diastolic, both become
  `suspicious` and are not used.
- The raw reading is always kept next to the cleaned value and its status, and the nurse sees all
  three.

## 2. Escalation rules (`escalation_rules.py`, `red_flags.py`)

### Red-flag text detection

`red_flags.PATTERNS` holds 29 regular-expression families, one per official red-flag code, with
English, Hindi, Telugu, Bengali, Marathi and transliterated phrasings taken from training-period
complaints. `rules()` adds context-dependent codes (for example `HIGH_FEVER_INFANT`,
`PREGNANCY_BLEEDING`, `ECLAMPSIA_SIGNS`, `SEPSIS_SIGNS`), bringing coverage to all 30 official codes
(`test_official_integrity_and_code_coverage`). Every detected red flag is Level 2 evidence.

Negation is handled in `present()`. A match does not count when:

- a negation or history cue comes up to four words before it ("no", "denies", "without",
  "history of", "family history of", "years ago", "if"),
- it is directly followed by "years ago", "in the past", "absent" or "denied",
- it is directly followed by a Hindi, Telugu or Tamil/Kannada negation ("नहीं", "nahi", "లేదు",
  "ledu", "illa", "ille"). So "सीने में दर्द नहीं है" is not chest pain, but "dard kam nahi ho raha" (pain not
  easing) still is.

Context rules include: child danger signs only under 5; cardiac chest pain not when the pain is on
coughing; sweating with breathlessness, vomiting, giddiness or weakness and no fever counts as an
atypical cardiac presentation; diabetic emergencies only with diabetic context; fever with
confusion counts as sepsis (15 and over) or meningitis (under 15); heat stroke suppresses
sepsis and meningitis.

### Vital-sign and symptom levels

| Level | Evidence |
|---|---|
| 1 | Immediate life-saving phrases (unresponsive, gasping, blue lips, still convulsing, uncontrolled bleeding); poisoning with heavy secretions; low sugar with altered consciousness; shock triad; allergic collapse; SpO₂ < 85, or < 90 with respiratory distress; systolic below the age-specific limit (80 from age 10, 70 + 2 × age for ages 1–9, 70 for infants, 60 under one month); child under 8 with pulse < 60 |
| 2 | Any red-flag code; SpO₂ < 92; temperature ≤ 35 °C (< 36 in infants); age-specific high pulse (≥ 131 from 16, > 120 at 8–15, > 140 at 3–7, > 160 under 3, > 180 under 3 months); pulse ≤ 40 from age 8; systolic ≤ 90 from age 10 or ≥ 220 from 16; pregnancy with BP ≥ 160 or diastolic ≥ 110 |
| 3 (floor) | Amber vitals: SpO₂ 92–93, temperature ≥ 39.1 (not infants), pulse 111–130 from age 16, pregnancy BP 140–159 or diastolic 90–109 |
| 4 (floor) | Infant younger than three months |

Levels 3 and 4 are floors. The model can choose a more urgent level, never a less urgent one.

## 3. Abstention (`abstention.py`)

The assistant returns **ABSTAIN**, meaning "send to a nurse now", when:

1. the complaint is empty or uninformative ("opd", "check", "doctor ko dikhana hai", only
   punctuation) **and** at most one of BP, pulse, temperature and SpO₂ is usable; this is the primer's
   unassessable criterion,
2. any measurement is `suspicious` or `invalid` (recheck it), or
3. age is 0 years with no months recorded (confirm infant age).

Missing optional measurements alone never cause abstention. If the model file is missing or fails
its fingerprint check, non-emergency visits are also sent to review, with the reason "Model
unavailable. Send to nurse now."

The official scorer treats abstention on a true emergency as a catch and charges 1.5 for abstaining
on an assessable visit. On the holdout, all 43 unassessable visits and 81 others were sent to
review (124 in total, 5.43 %).

## 4. Department routing

- Level 1 or 2 always goes to **Emergency/Casualty**.
- Otherwise the department head's most likely non-emergency department is used.
- Under 12 years, General Medicine and Pulmonology/Chest & TB are routed to **Paediatrics**.

## Backend adapter

`backend/app/services/assessments/safety_rules.SafetyRules.check()` runs the same `clean` and
`rules` on the live form for the "emergency check" preview and the nurse-confirmed red-flag
checkboxes. It adds a nurse-confirmed severe respiratory distress when ticked. `demo_rules.json` in
the same folder is still loaded by path, but `SafetyRules.load()` ignores its contents. It belongs to
the first prototype and is still referenced by `ml/legacy/`.

## Tests

`tests/safety/test_safety_rules.py`: exact vital boundaries, raw values preserved, critical
precedence and multi-label flags, multilingual red flags forcing emergency, benign lookalikes not
flagged, and post-negation not cancelling a later red flag. `tests/integration/test_workflow.py`
covers the same rules through the API.
