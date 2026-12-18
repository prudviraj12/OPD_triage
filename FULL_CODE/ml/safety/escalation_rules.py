"""Hard-coded escalation rules that override the model on critical findings."""

import math
import re

from .red_flags import (
    CHEST_NOT_CARDIAC,
    FEVER,
    PATTERNS,
    SWEAT,
    SWEAT_COMPANION,
    normal,
    present,
)
from .vital_validation import RANGES


def rules(row, audit):
    text = normal(row.get("chief_complaint"))
    age = (
        float(row["age_years"]) if row.get("age_years") not in ("", None) else math.nan
    )
    months = (
        float(row["age_months"])
        if row.get("age_months") not in ("", None)
        else math.nan
    )
    infant = age < 1 and months < 3
    pregnant = row.get("pregnant") == "Y"
    s, d, h, t, o = [
        audit[k]["value"] if audit[k]["value"] is not None else math.nan for k in RANGES
    ]
    flags = {k for k, pat in PATTERNS.items() if present(pat, text)}
    if not age < 5:
        flags.discard("CHILD_DANGER_SIGNS")
    if CHEST_NOT_CARDIAC.search(text):
        flags.discard("CHEST_PAIN_CARDIAC")
    if present(SWEAT, text) and present(SWEAT_COMPANION, text) and not FEVER.search(text):
        flags.add("CHEST_PAIN_CARDIAC")
    if pregnant and present(r"vaginal bleeding", text):
        flags.add("PREGNANCY_BLEEDING")
    if infant and t >= 38:
        flags.add("HIGH_FEVER_INFANT")
    if age < 18 and present(r"scorpion sting", text):
        flags.add("SCORPION_STING")
    context = (
        normal(row.get("known_conditions"))
        + " "
        + normal(row.get("current_medications"))
    )
    diabetic = bool(
        re.search(r"diabet|insulin|metformin|sugar|\bdm\b", context + " " + text)
    )
    fever = present(r"fever|bukhar|jwaram|high temperature", text)
    confused = "ALTERED_SENSORIUM" in flags
    if (
        (diabetic or age >= 65)
        and present(r"ghabrahat|sudden uneasiness", text)
        and present(r"sweat|pasina|breathless|gas discomfort", text)
    ):
        flags.add("CHEST_PAIN_CARDIAC")
    if (
        pregnant
        and present(r"bleeding|spotting", text)
        and not present(r"gum|nose|wound", text)
    ):
        flags.add("PREGNANCY_BLEEDING")
    late_pregnancy = present(
        r"third.trimester|late pregnan|[7-9] months pregnant|[3-4][0-9] weeks pregnant",
        text,
    )
    if late_pregnancy and present(
        r"baby movements less|reduced fetal movement|baby not moving|absent baby movements",
        text,
    ):
        flags.add("REDUCED_FETAL_MOVEMENT")
    postpartum = present(r"recently delivered|after delivery|postpartum", text)
    after_twenty = late_pregnancy or present(
        r"(?:2[1-9]|3[0-9]|4[0-2]) weeks pregnant", text
    )
    if (after_twenty or postpartum) and present(
        r"severe headache|blurred vision|upper.abdominal pain|face swelling|fits", text
    ):
        flags.add("ECLAMPSIA_SIGNS")
    if fever and present(r"neck stiffness|stiff neck|gardan akad", text):
        flags.add("MENINGITIS_SIGNS")
    if fever and confused and "HEAT_STROKE" not in flags:
        if age >= 15 and "MENINGITIS_SIGNS" not in flags:
            flags.add("SEPSIS_SIGNS")
        elif age < 15 and not (
            "SEIZURE" in flags
            and 0.5 <= (months / 12 if age < 1 else age) <= 5
            and present(r"sleepy after", text)
        ):
            flags.add("MENINGITIS_SIGNS")
    if fever and re.search(r"chemotherapy|on chemo", context + " " + text):
        flags.add("SEPSIS_SIGNS")
    if "HEAT_STROKE" in flags:
        flags.difference_update({"SEPSIS_SIGNS", "MENINGITIS_SIGNS"})
    if present(
        r"loose motions|burning urine|vaginal discharge|right lower abdominal|pelvic pain|jaundice",
        text,
    ):
        flags.discard("DENGUE_WARNING")
    if "POISONING" in flags and present(
        r"after a (?:quarrel|fight)|after an argument", text
    ):
        flags.add("SUICIDAL")
    if not diabetic:
        flags.difference_update({"DKA_SIGNS", "HYPOGLYCAEMIA"})
    elif present(r"low sugar|low glucose", text) and confused:
        flags.add("HYPOGLYCAEMIA")
    if age < 5 and "SEIZURE" in flags:
        flags.add("CHILD_DANGER_SIGNS")
    evidence = []

    def hit(condition, level, message):
        if condition:
            evidence.append(dict(id=message, message=message, level=level))

    for flag in sorted(flags):
        hit(True, 2, "RF_" + flag)
    hit(
        present(
            r"unresponsive|responds only to pain|not responding|convulsing (?:now|on arrival)|still convulsing|gasping|blue lips|throat (?:is )?closing|uncontrolled major bleeding|bleeding (?:that )?(?:will not|won't) stop",
            text,
        ),
        1,
        "Immediate life-saving intervention",
    )
    hit(
        "POISONING" in flags and present(r"frothing|heavy secretions", text),
        1,
        "Poisoning with heavy secretions",
    )
    hit(
        "HYPOGLYCAEMIA" in flags and "ALTERED_SENSORIUM" in flags,
        1,
        "Low sugar with altered consciousness",
    )
    hit(
        present("collapse", text)
        and present("cold clammy", text)
        and present("weak fast pulse", text),
        1,
        "Shock",
    )
    hit("ANAPHYLAXIS" in flags and present("collapse", text), 1, "Allergic collapse")
    hit(
        o < 85 or (o < 90 and "RESP_DISTRESS" in flags), 1, "Critical oxygen saturation"
    )
    low_bp = (
        80
        if age >= 10
        else 70 + 2 * age
        if age >= 1
        else 60
        if months < 1
        else 70
        if months >= 1
        else math.nan
    )
    hit(s < low_bp, 1, "Severe age-specific hypotension")
    hit(age < 8 and h < 60, 1, "Child pulse below 60")
    hit(o < 92, 2, "Oxygen saturation below 92%")
    hit(t <= 35 or (infant and t < 36), 2, "Low temperature")
    hit(
        (age >= 16 and h >= 131)
        or (8 <= age < 16 and h > 120)
        or (3 <= age < 8 and h > 140)
        or (age < 3 and h > (180 if infant else 160)),
        2,
        "Age-specific high pulse",
    )
    hit(age >= 8 and h <= 40, 2, "Low pulse")
    hit(
        (age >= 10 and s <= 90) or (age >= 16 and s >= 220),
        2,
        "Danger-zone systolic pressure",
    )
    hit(pregnant and (s >= 160 or d >= 110), 2, "Severe pregnancy blood pressure")
    hit(
        92 <= o <= 93
        or (not infant and t >= 39.1)
        or (age >= 16 and 111 <= h <= 130)
        or (pregnant and (140 <= s < 160 or 90 <= d < 110)),
        3,
        "Amber vital sign",
    )
    hit(infant, 4, "Infant younger than three months")
    for item in evidence:
        label = item["id"].lower()
        if "oxygen" in label:
            item["reading"] = f"{o:g}%"
        elif "pressure" in label or "hypotension" in label:
            item["reading"] = f"{s:g}/{d:g} mmHg"
        elif "pulse" in label:
            item["reading"] = f"{h:g} beats/min"
        elif "temperature" in label or item["id"] == "RF_HIGH_FEVER_INFANT":
            item["reading"] = f"{t:g} °C"
    return evidence
