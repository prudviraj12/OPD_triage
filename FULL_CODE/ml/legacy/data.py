import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from pydantic import ValidationError
from sklearn.model_selection import GroupShuffleSplit

from backend.app.schemas import IntakeInput, VITAL_LABELS
from ml.legacy.legacy_assessment import NUMERIC_FEATURES, features
from .generate import PROFILES
DEPARTMENTS = {profile[1] for profile in PROFILES}
from backend.app.services.assessments.language import lexicon_extract

REQUIRED = {"record_id", "patient_id", "age", "complaint", "triage", "department"}
OPTIONAL = {"gender", "language", "duration_hours", "severity", "history", "conditions",
            "medications", "allergies", "unavailable", "split", *VITAL_LABELS}
SPLITS = {"train": "train", "val": "validation", "valid": "validation", "validation": "validation", "test": "test"}


@dataclass
class Record:
    raw: dict
    intake: IntakeInput
    triage: int
    department: str


def read_records(path: Path, mapping: Path | None = None) -> tuple[list[Record], int]:
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    options = json.loads(mapping.read_text(encoding="utf-8-sig")) if mapping else {}
    columns = options.get("columns", {})
    values = options.get("values", {})
    if set(columns) - (REQUIRED | OPTIONAL) or set(values) - {"triage", "department", "gender", "language", "split"}:
        raise ValueError("The mapping contains an unsupported canonical field.")
    source_columns = {
        key: columns.get(key, key) for key in sorted(REQUIRED | OPTIONAL)
        if columns.get(key, key) in frame.columns
    }
    explicitly_missing = set(columns) - set(source_columns)
    absent = REQUIRED - set(source_columns)
    if absent or explicitly_missing:
        raise ValueError(f"Missing CSV columns for: {', '.join(sorted(absent | explicitly_missing))}.")
    if len(set(source_columns.values())) != len(source_columns):
        raise ValueError("Map each canonical field to a distinct source column.")
    canonical = frame[list(source_columns.values())].rename(columns={value: key for key, value in source_columns.items()})
    records = []
    record_ids: dict[str, tuple] = {}
    signatures: dict[tuple, tuple] = {}
    duplicates = 0
    for number, row in enumerate(canonical.to_dict(orient="records"), start=2):
        for key, translations in values.items():
            if key in row:
                row[key] = str(translations.get(row[key], row[key]))
        row.update({key: row[key].strip() for key in ("record_id", "patient_id", "department", "triage")})
        if "split" in row:
            row["split"] = SPLITS.get(row["split"].strip().casefold())
            if row["split"] is None:
                raise ValueError(f"Row {number} has an invalid split. Use train, validation or test.")
        try:
            intake = IntakeInput(
                age=row["age"], complaint=row["complaint"], gender=row.get("gender") or "unspecified",
                language=row.get("language") or "auto", duration_hours=row.get("duration_hours") or None,
                severity=row.get("severity") or None, history=row.get("history", ""),
                conditions=row.get("conditions", ""), medications=row.get("medications", ""), allergies=row.get("allergies", ""),
                vitals={**{key: row.get(key) or None for key in VITAL_LABELS},
                        "unavailable": [value.strip() for value in row.get("unavailable", "").split("|") if value.strip()]},
            )
            triage, department = int(row["triage"]), row["department"]
            if not row["record_id"] or not row["patient_id"] or triage not in range(1, 6) or department not in DEPARTMENTS:
                raise ValueError("Missing identifier or unsupported reference label.")
        except ValidationError as error:
            fields = [".".join(map(str, item["loc"])) for item in error.errors()]
            raise ValueError(f"Row {number} failed intake validation for {', '.join(fields)}.") from None
        except ValueError:
            raise ValueError(f"Row {number} has an invalid identifier, triage level or department.") from None
        signature = (*intake.model_dump(exclude={"vitals"}).values(),
                     *(getattr(intake.vitals, key) for key in VITAL_LABELS), tuple(sorted(intake.vitals.unavailable)))
        label_and_split = (triage, department, row.get("split"))
        previous = signatures.get(signature)
        previous_id = record_ids.get(row["record_id"])
        if previous is not None and previous != label_and_split:
            raise ValueError(f"Row {number} duplicates an intake with conflicting labels or split assignments.")
        if previous_id is not None and previous_id != (signature, label_and_split, row["patient_id"]):
            raise ValueError(f"Row {number} reuses a record ID with different information.")
        record_ids[row["record_id"]] = (signature, label_and_split, row["patient_id"])
        if previous is not None:
            duplicates += 1
            continue
        signatures[signature] = label_and_split
        records.append(Record(row, intake, triage, department))
    return records, duplicates


def split_records(records: list[Record], seed: int) -> dict[str, list[Record]]:
    if not records:
        raise ValueError("The dataset is empty.")
    if "split" in records[0].raw:
        groups: dict[str, str] = {}
        partitions = {split: [] for split in ("train", "validation", "test")}
        for record in records:
            patient = record.raw["patient_id"]
            split = record.raw["split"]
            if groups.setdefault(patient, split) != split:
                raise ValueError("A patient occurs in multiple organiser-provided splits.")
            partitions[split].append(record)
        if not partitions["train"] or not partitions["test"]:
            raise ValueError("The organiser-provided splits must include train and test.")
        if not partitions["validation"]:
            training = partitions["train"]
            training_groups = [row.raw["patient_id"] for row in training]
            if len(set(training_groups)) < 2:
                raise ValueError("At least two training patient groups are required to create a validation partition.")
            train_index, validation_index = next(
                GroupShuffleSplit(n_splits=1, test_size=0.18, random_state=seed).split(training, groups=training_groups)
            )
            partitions["train"] = [training[index] for index in train_index]
            partitions["validation"] = [training[index] for index in validation_index]
        return partitions
    if len({row.raw["patient_id"] for row in records}) < 10:
        raise ValueError("At least ten distinct patient groups are required for an automatic split.")
    groups = [row.raw["patient_id"] for row in records]
    train_index, held_index = next(GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=seed).split(records, groups=groups))
    held = [records[index] for index in held_index]
    validation, test = next(GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=seed + 1)
                            .split(held, groups=[row.raw["patient_id"] for row in held]))
    return {"train": [records[index] for index in train_index], "validation": [held[index] for index in validation],
            "test": [held[index] for index in test]}


def record_features(record: Record) -> dict:
    summary = lexicon_extract(record.intake.complaint, record.intake.language)
    return features(record.intake, summary.positive)


def matrix(records: list[Record]) -> pd.DataFrame:
    return pd.DataFrame([record_features(record) for record in records], columns=NUMERIC_FEATURES, dtype=float)
