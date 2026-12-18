"""Hard-coded safety layer: vital-sign boundaries, measurement cleaning, critical precedence,
multilingual red flags and negation. These rules override the model."""


import pytest

from ml.safety.abstention import review_reason
from ml.safety.escalation_rules import rules
from ml.safety.vital_validation import clean
from ml.inference.predictor import decide


@pytest.mark.parametrize(
    "age,months,pregnant,field,values,levels",
    [
        (30, None, None, "spo2_pct", (84, 85, 86), (1, 2, 2)),
        (30, None, None, "spo2_pct", (91, 92, 93, 94), (2, 3, 3, 5)),
        (30, None, None, "temp_c", (34.9, 35, 35.1), (2, 2, 5)),
        (30, None, None, "temp_c", (39, 39.1, 39.2), (5, 3, 3)),
        (0, 2, None, "temp_c", (35.9, 36, 36.1, 37.9, 38, 38.1), (2, 4, 4, 4, 2, 2)),
        (0, 3, None, "temp_c", (37.9, 38, 38.1), (5, 5, 5)),
        (0, 2, None, "pulse_bpm", (179, 180, 181), (4, 4, 2)),
        (0, 3, None, "pulse_bpm", (159, 160, 161), (5, 5, 2)),
        (2, None, None, "pulse_bpm", (159, 160, 161), (5, 5, 2)),
        (3, None, None, "pulse_bpm", (139, 140, 141), (5, 5, 2)),
        (7, None, None, "pulse_bpm", (59, 60, 61), (1, 5, 5)),
        (8, None, None, "pulse_bpm", (39, 40, 41, 119, 120, 121), (2, 2, 5, 5, 5, 2)),
        (
            16,
            None,
            None,
            "pulse_bpm",
            (39, 40, 41, 110, 111, 112, 130, 131, 132),
            (2, 2, 5, 5, 3, 3, 3, 2, 2),
        ),
        (0, 0, None, "bp_systolic", (59, 60, 61), (1, 4, 4)),
        (0, 1, None, "bp_systolic", (69, 70, 71), (1, 4, 4)),
        (1, 12, None, "bp_systolic", (71, 72, 73), (1, 5, 5)),
        (9, None, None, "bp_systolic", (87, 88, 89), (1, 5, 5)),
        (10, None, None, "bp_systolic", (79, 80, 81, 89, 90, 91), (1, 2, 2, 2, 2, 5)),
        (16, None, None, "bp_systolic", (219, 220, 221), (5, 2, 2)),
        (
            30,
            None,
            "Y",
            "bp_systolic",
            (139, 140, 141, 159, 160, 161),
            (5, 3, 3, 3, 2, 2),
        ),
        (
            30,
            None,
            "Y",
            "bp_diastolic",
            (89, 90, 91, 109, 110, 111),
            (5, 3, 3, 3, 2, 2),
        ),
    ],
)
def test_exact_vital_boundaries(age, months, pregnant, field, values, levels):
    for value, level in zip(values, levels):
        row = dict(age_years=age, age_months=months, pregnant=pregnant)
        if field == "bp_systolic":
            row["bp_diastolic"] = 30
        if field == "bp_diastolic":
            row["bp_systolic"] = 130
        row[field] = value
        assert min((e["level"] for e in rules(row, clean(row))), default=5) == level


@pytest.mark.parametrize(
    "row,key,value,state",
    [
        ({}, "temp_c", None, "missing"),
        ({"temp_c": 104}, "temp_c", 40, "converted"),
        ({"temp_c": 23}, "temp_c", None, "invalid"),
        ({"spo2_pct": 999}, "spo2_pct", None, "invalid"),
        ({"pulse_bpm": "bad"}, "pulse_bpm", None, "invalid"),
        ({"bp_systolic": 0, "bp_diastolic": 0}, "bp_systolic", None, "missing"),
        ({"bp_systolic": 180}, "bp_systolic", None, "suspicious"),
        ({"bp_systolic": 60, "bp_diastolic": 90}, "bp_diastolic", None, "suspicious"),
    ],
)
def test_clean_preserves_raw(row, key, value, state):
    assert clean(row)[key] == dict(raw=row.get(key), value=value, status=state)


def test_critical_precedence_and_multilabel():
    def forbidden():
        raise AssertionError("Critical path attempted model access")

    row = dict(age_years=3, chief_complaint="Snakebite and slurred speech", spo2_pct=82)
    result = decide([row], forbidden)[0]
    assert result["priority"] == 1 and result["department"] == "Emergency/Casualty"
    assert result["red_flags"] == ["RF_SNAKEBITE", "RF_STROKE_SIGNS"]
    assert review_reason({"age_years": 0}, clean({}))
    assert (
        decide(
            [
                dict(
                    age_years=45, chief_complaint="denies snakebite", pregnant="unknown"
                )
            ],
            lambda: None,
        )[0]["red_flags"]
        == []
    )


@pytest.mark.parametrize(
    "age,conditions,complaint,flag",
    [
        (84, "BP", "humkko khansi mein bahut khoon aaya, katori bhar", "RF_SEVERE_BLEEDING"),
        (53, "NA", "MY DAUGHTER HAD CONVULSIONS SUNCE MORNING", "RF_SEIZURE"),
        (34, "", "3 घंटे पहले तेज़ गाड़ी ने टक्कर मारी कई जगह चोट", "RF_TRAUMA_MAJOR"),
        (
            68,
            "DM",
            "naaku neerasam ga undi, chematalu padutunnayi inka aayasam ga undi",
            "RF_CHEST_PAIN_CARDIAC",
        ),
        (42, "N/A", "khet mein keetnasshak chhidakte samay, jee machal raha hai", "RF_POISONING"),
        (26, "asthma", "2 ghonta aage onek pure gecheh", "RF_BURNS_MAJOR"),
        (38, "", "saheb chhatit dukhtay, dham lagtoy", "RF_CHEST_PAIN_CARDIAC"),
    ],
)
def test_multilingual_red_flags_force_emergency(age, conditions, complaint, flag):
    row = dict(age_years=age, known_conditions=conditions, chief_complaint=complaint)
    result = decide([row], lambda: pytest.fail("Red flag path used the model"))[0]
    assert flag in result["red_flags"]
    assert result["priority"] <= 2 and result["department"] == "Emergency/Casualty"


@pytest.mark.parametrize(
    "complaint,flag",
    [
        ("bukhar hai, khaansi aane par chhati mein dard", "RF_CHEST_PAIN_CARDIAC"),
        ("खाँसने पर सीने में दर्द, बुखार है", "RF_CHEST_PAIN_CARDIAC"),
        ("bahut dinon se khaansi, balgam mein khoon ki lakeer", "RF_SEVERE_BLEEDING"),
        ("fisal kar gir gaye, haddi toot gayi lagti hai", "RF_TRAUMA_MAJOR"),
        ("fever with chills and sweating, vomiting", "RF_CHEST_PAIN_CARDIAC"),
        ("history of convulsions years ago, needs refill", "RF_SEIZURE"),
        ("मुझे दो दिन से बुखार और खांसी है। सीने में दर्द नहीं है।", "RF_CHEST_PAIN_CARDIAC"),
        ("seene mein dard nahi hai, bas bukhar hai", "RF_CHEST_PAIN_CARDIAC"),
        ("chest pain nahi hai, khansi hai", "RF_CHEST_PAIN_CARDIAC"),
        ("jwaram undi, gunde noppi ledu", "RF_CHEST_PAIN_CARDIAC"),
    ],
)
def test_multilingual_red_flags_keep_benign_lookalikes(complaint, flag):
    row = dict(age_years=40, chief_complaint=complaint)
    assert flag not in {e["id"] for e in rules(row, clean(row))}


@pytest.mark.parametrize(
    "complaint,flag",
    [
        ("chhati mein dard kam nahi ho raha, pasina aa raha", "RF_CHEST_PAIN_CARDIAC"),
        ("khoon ruk nahi raha", "RF_SEVERE_BLEEDING"),
    ],
)
def test_later_negation_does_not_cancel_red_flag(complaint, flag):
    row = dict(age_years=40, chief_complaint=complaint)
    assert flag in {e["id"] for e in rules(row, clean(row))}
