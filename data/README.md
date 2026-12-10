# OPD dataset guide

The local generator populates `data/demo/patients.csv` with development-only synthetic records. It includes fictional vitals, complaints in English, Telugu and Hindi, and contextual fields. `python -m ml.generate --count 30000` creates a larger development dataset.

## Canonical CSV fields

| Fields | Meaning |
| --- | --- |
| `record_id`, `patient_id` | Unique encounter ID and stable patient/group ID |
| `age`, `complaint` | Age in whole years and original complaint |
| `triage`, `department` | Reference integer level from 1 to 5 and the canonical department name |
| `gender`, `language` | Optional categorical intake fields with codes used in the API |
| `duration_hours`, `severity` | Optional duration in hours and reported severity from 0 to 10 |
| `systolic`, `diastolic`, `heart_rate`, `respiratory_rate`, `temperature`, `spo2` | Optional numeric measurements in mmHg, bpm, breaths/min, °C and percent |
| `history`, `conditions`, `medications`, `allergies` | Optional fictional or synthetic context |
| `unavailable` | Pipe-separated names of measurements explicitly unavailable. Leave their value cells blank. |
| `split` | Optional organiser labels `train`, `validation` and `test`. A train/test-only partition is also supported. |

CSV input uses UTF-8. A blank optional numerical value stays missing. Structured symptom categories are encoded as multihot features. Patient and visit identifiers, language labels, and outcome labels are excluded from prediction features. Exact duplicates are counted. Conflicting duplicate labels, patients assigned to multiple splits and invalid rows produce an actionable import error.

Use [column_mapping.example.json](column_mapping.example.json) as a starting point for the organiser schema. Specify each canonical field’s source name in `columns`, and edit any exact value mappings in `values`. Canonical department names come from the [department catalogue](../backend/app/services/catalog.py). Verify the organiser’s label semantics before mapping. Keep the input CSV and run-specific mapping local.
