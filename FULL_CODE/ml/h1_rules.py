"""Independent rules for the H1 synthetic teaching rubric."""

import math
import re
import unicodedata

RANGES = {
    "bp_systolic": (20, 260),
    "bp_diastolic": (20, 260),
    "pulse_bpm": (25, 250),
    "temp_c": (30, 45),
    "spo2_pct": (50, 100),
}
EMPTY = {
    "",
    "doctor ko dikhana hai",
    "language not understood",
    "opd",
    "same",
    "check",
    "na",
    "nil",
    "xx",
    "unknown",
    "dikhana hai",
    "dr ko dikhana hai",
    "doctor se milna hai",
    "opd ticket",
    "patient not able to explain",
    "pt lang not understood",
    "asdf",
}


def normal(value):
    return unicodedata.normalize("NFKC", str(value or "")).casefold().strip()


def clean(row):
    audit = {}
    for key, (low, high) in RANGES.items():
        raw = row.get(key)
        value = None
        status = "missing"
        if raw not in ("", None):
            try:
                value = float(raw)
            except (ValueError, TypeError):
                value = math.nan
            status = "valid"
            if key == "temp_c" and 86 <= value <= 113:
                value = round((value - 32) * 5 / 9, 6)
                status = "converted"
            if not low <= value <= high:
                status = (
                    "missing" if key.startswith("bp_") and value == 0 else "invalid"
                )
                value = None
        audit[key] = dict(raw=raw, value=value, status=status)
    s, d = (audit[k] for k in ("bp_systolic", "bp_diastolic"))
    if None in (s["value"], d["value"]) or s["value"] <= d["value"]:
        for item in (s, d):
            if item["value"] is not None:
                item.update(status="suspicious", value=None)
    return audit


# Each expression describes affirmative evidence within one complaint clause.
# Multilingual alternatives come from training-period complaints (arrival before Aug 27).
# Each was checked against labelled training visits before inclusion.
PATTERNS = {
    "CHEST_PAIN_CARDIAC": r"\bchest (?:pressure|heaviness|tightness|pain)\b|seene mein (?:dabav|dard)|सीने में दर्द"
    r"|(?:chhati|chati|chhaati|seene|chest|sine|buke?|chhatit|nenju|gunde|छाती|सीने)\W+(?:\w+\W+){0,2}"
    r"(?:dard|bhaar|bojh|jakdan|pressure|byatha|dukh|vali|noppi|jad|heav|भारीपन|दर्द|पर बोझ)"
    r"|heavy feel\w* in (?:the )?ce\w*tre of chest"
    r"|pain (?:going|spreading) to (?:the )?(?:left|jaw|back)|left (?:hand|arm|shoulder) (?:also )?heavy"
    r"|(?:baayen|left|davya|bam) (?:haath|haat|haate|hand|arm|haatat)|jabde|बाएँ हाथ",
    "STROKE_SIGNS": r"face droop|slurred speech|one.sided weakness|muh tedha",
    "RESP_DISTRESS": r"cannot speak (?:in )?full sentences|struggl\w* to breathe|chest indrawing|pasli chal|choking on",
    "ALTERED_SENSORIUM": r"unresponsive|unconscious|new confusion|not recogni[sz]ing|not responding|drowsy|confused|behosh",
    "SEIZURE": r"convulsing|had a fit|seizure (?:now|today)|just had (?:a )?seizure|jhatke"
    r"|\bconvulsions?\b|seizure attack|jerking of \w+ and legs"
    r"|\bfits? (?:aaye|aa rahe|vach|vast|going on)|after (?:the )?fits?\b|since the fit"
    r"|daura pada|mirgi+ ka daura|khichuni hoy|\bvalippu|झटके आ",
    "SEVERE_BLEEDING": r"vomit\w* blood|black tarry stools?|bleeding (?:that )?(?:will not|won't) stop|uncontrolled (?:major )?bleeding|khoon ki ulti"
    r"|(?:khaa?n?si|cough\w*)\W+(?:\w+\W+){0,4}(?:bahut|bohot|bhot|lot of|cupful|katori|fresh|nraya)\W+(?:\w+\W+){0,1}(?:khoon|blood|ratham)"
    r"|fresh blood\W+(?:\w+\W+){0,2}(?:with )?cough|(?:blood|khoon)\W+(?:\w+\W+){0,3}(?:with|ke saath) (?:cough|khaa?n?si)"
    r"|खाँसी के साथ (?:\S+ )?खून|khoon (?:ruk|band) (?:nahi|nhi|nai|na)\b"
    r"|blood in vomit|rokto bomi|raktam vaanthi|khoon ki u+l?ti|bleeding a lot",
    "PREGNANCY_BLEEDING": r"heavy bleeding after delivery|postpartum haemorrhage|bleeding in pregnancy",
    "ECLAMPSIA_SIGNS": r"(?:late pregnan|third trimester|recently delivered|after delivery).{0,50}(?:severe headache|blurred vision|fits)",
    "REDUCED_FETAL_MOVEMENT": r"(?:third trimester|third.trimester|nine months pregnant).{0,50}(?:baby not moving|reduced (?:baby|fetal) movement)",
    "POISONING": r"(?:swallowed|drank|ingested).{0,20}(?:pesticide|rat poison|kerosene|insecticide)|overdose of tablets"
    r"|keet\w*nas+h?ak|keede maarne ki dawai|insecticide|pesticide|phosphate wali dawai"
    r"|zeher kha|zahar kha|ज़हर खा|rat (?:poison|killer)|chuha maar|mitti ka te+l pee|kerosene"
    r"|neend ki goliyan kha|saari goliyan kha|took poison|(?:spray|sprya)\w* karte",
    "SNAKEBITE": r"snake\s?bite|bitten by (?:a )?snake|saanp ne kaata|साँप ने काटा",
    "SCORPION_STING": r"scorpion sting.{0,50}(?:sweating|vomiting|cold limbs|breathless)",
    "SEVERE_DEHYDRATION": r"(?:diarrh\w+|vomiting).{0,50}(?:sunken eyes|unable to drink|very little urine|very slow skin pinch)",
    "CHILD_DANGER_SIGNS": r"unable to (?:drink|breastfeed)|vomiting everything|unconscious|convulsing",
    "SEPSIS_SIGNS": r"fever.{0,45}(?:cold limbs|cold clammy|very little urine|on chemotherapy)",
    "MENINGITIS_SIGNS": r"fever.{0,45}(?:neck stiffness|stiff neck)",
    "DENGUE_WARNING": r"(?:day [2-7] of fever|fever (?:for )?[2-7] days).{0,50}(?:bleeding gums|persistent vomiting|black stools|abdominal pain)",
    "SUICIDAL": r"suicidal|want to (?:die|end my life)|self.harm attempt|does not want to live",
    "ACUTE_PSYCHOSIS_AGITATION": r"violent (?:and|behaviour)|threatening to (?:kill|hurt) others",
    "TRAUMA_MAJOR": r"hit by (?:a )?(?:truck|bus)|fell from (?:a |the )?(?:roof|tree|first floor)|head injury.{0,35}(?:blackout|vomiting|confusion)"
    r"|(?:gaadi|bus|truck|car) ne (?:\w+ )?takkar|takkar ma\w*|टक्कर|(?:bus|road) accident"
    r"|highway (?:lo |pe )?(?:\w+ )?accident|multiple injuries|kai jagah chot|कई जगह चोट"
    r"|poore badan pe chot|chala chotla|(?:chhat|ped|roof|tree) se gir|fell from"
    r"|(?:sar|sir|sr|सिर) (?:pe|mein|में) (?:\w+ )?(?:chot|चोट).{0,40}(?:behosh|hosh n|ulti|yaad nahi|बहकी|उल्टी)",
    "ANAPHYLAXIS": r"throat (?:is )?closing|allergic reaction.{0,40}(?:swelling|breathing difficulty)",
    "DKA_SIGNS": r"(?:very high sugar|very high glucose).{0,40}(?:vomiting|deep fast breathing|drowsy)",
    "HYPOGLYCAEMIA": r"(?:low sugar|low glucose).{0,40}(?:confusion|confused|sweating|shaking|drowsy)",
    "HEAT_STROKE": r"(?:heat exposure|working in the sun).{0,55}(?:confused|collapse)",
    "ACUTE_ABDOMEN": r"(?:severe abdominal pain|severe belly pain).{0,45}(?:distended|hard belly|no stool or gas)",
    "THUNDERCLAP_HEADACHE": r"worst.ever headache|worst headache of my life",
    "TESTICULAR_TORSION": r"sudden severe testicular pain",
    "EYE_EMERGENCY": r"(?:chemical|lime|acid) splash.{0,22}eye|sudden (?:loss of vision|vision loss)",
    "BURNS_MAJOR": r"(?:large|extensive) burns|burns (?:of|on|to) (?:the )?(?:face|chest)"
    r"|(?:bahut|bht|bohot|onek|khub|badly|severely|face|chest|body)\W+(?:\w+\W+){0,2}"
    r"(?:burnt|burned|jal ga\w*|pu[rd]e ?ge(?:ch|s)\w*)",
}
# Pain on coughing, after meals or from the chest wall is not cardiac chest pain.
CHEST_NOT_CARDIAC = re.compile(
    r"after (?:a meal|meals|coughing)|chest.wall|chest injury|khaa*n?sne|khaa+n?si aane"
    r"|खाँसने|kashle|khokly|on cough|while cough|when cough|irumum|coughing"
)
# Sweating with breathlessness, vomiting, giddiness or weakness, without fever,
# is treated as an atypical cardiac presentation.
SWEAT = r"sweat|pasina|पसीना|ghaam|viyarv|chemat"
SWEAT_COMPANION = (
    r"breath|brth|saans|साँस|aayasam|ayasam|shash|moochu|dham|vomit|ulti|उल्टी|vaanth"
    r"|vandhi|vndhi|bomi|giddy|chakkar|चक्कर|tirug|ghurch|dizz|weak|thakan|थकान"
    r"|neerasam|jaan nahi|durbol|sorvaa|tired|spinning"
)
FEVER = re.compile(
    r"fever|bukhar|jwar|jvar|\bjor\b|temperature|kaaichal|taap|malaria|chills|kaanp"
)
PATTERNS = {k: re.compile(v) for k, v in PATTERNS.items()}
NEG = re.compile(
    r"(?:\bnot have\b|\bno\b|\bdenies\b|\bwithout\b|\bno longer\b|history of|years ago|\bif\b|family history of)(?:\s+\w+){0,4}\s*$"
)


def present(pattern, text):
    return any(
        not NEG.search(text[: m.start()])
        and not re.match(
            r"\s+(?:years ago|in the past|absent|denied)\b", text[m.end() :]
        )
        for m in re.finditer(pattern, text)
    )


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


def review_reason(row, audit):
    text = normal(row.get("chief_complaint"))
    count = sum(
        audit[key]["value"] is not None
        for key in ("bp_systolic", "pulse_bpm", "temp_c", "spo2_pct")
    )
    if count <= 1 and (text in EMPTY or not any(c.isalpha() for c in text)):
        return "Insufficient complaint and usable measurements"
    if any(item["status"] in ("suspicious", "invalid") for item in audit.values()):
        return "Recheck conflicting or implausible measurements"
    if row.get("age_years") in (0, "0") and row.get("age_months") in ("", None):
        return "Confirm infant age in months"
