"""Shared extraction engine, conflict handling and adaptive questions (deterministic, no models)."""
from backend.app.services.intake.entity_extractor import SourceText, extract


def run(text, source="manual"):
    result = extract([SourceText(source, text)])
    return result, {(c.field, str(c.value)) for c in result["candidates"]}


def analyse(client, text, source="manual", current=None, verified=()):
    return client.post("/api/intake/extract", json={"sources": [{"source": source, "text": text}],
                                                    "current": current or {}, "verified": list(verified)}).json()


def test_example_from_brief():
    result, found = run("Patient is 45 years old, male, diabetic, complaining of stomach pain since yesterday.", "voice")
    assert {("age", "45"), ("gender", "male"), ("conditions", "Diabetes")} <= found
    duration = next(c for c in result["candidates"] if c.field == "duration_hours")
    assert duration.value == 24 and duration.needs_review  # approximate conversion flagged
    complaint = next(c for c in result["candidates"] if c.field == "complaint")
    assert complaint.value.startswith("stomach pain since yesterday")
    assert ("abdominal_pain", "present") in {(s["key"], s["state"]) for s in result["symptoms"]}


def test_negated_symptoms_and_conditions():
    result, found = run("I do not have chest pain. Not diabetic. सीने में दर्द नहीं है. No fever.")
    states = {(s["key"], s["state"]) for s in result["symptoms"]}
    assert ("chest_pain", "negated") in states and ("fever", "negated") in states
    assert ("conditions", "Diabetes") not in found
    assert any(s["label"] == "Denies diabetes" for s in result["statements"])


def test_family_history_is_not_patient_condition():
    _, found = run("My mother has diabetes. Father had a heart attack.")
    assert ("conditions", "Diabetes") not in found
    assert ("history", "Family history: Diabetes (mother)") in found


def test_previous_versus_current_symptoms():
    result, _ = run("History of asthma years ago. Now I have fever.")
    _, found = run("History of asthma years ago.")
    assert ("history", "History of asthma") in found
    assert ("fever", "present") in {(s["key"], s["state"]) for s in result["symptoms"]}


def test_historical_vs_current_measurements():
    result, _ = run("BP was 150/90 last week at home. BP 128/84, pulse 92, temp 101 F, SpO2 96%.")
    vitals = [(c.field, c.value, c.temporal) for c in result["candidates"] if c.field.startswith("vitals.")]
    assert ("vitals.systolic", 150.0, "reported") in vitals
    assert ("vitals.systolic", 128.0, "current") in vitals
    assert ("vitals.temperature", 38.3, "current") in vitals  # unit normalised from °F


def test_time_words_between_vital_and_value():
    """Found by scripts/benchmark_intake.py: "BP now 128/82" was missed."""
    result, found = run("BP now 128/82, pulse currently 88. Earlier BP was 150/95 last month.")
    vitals = {(c.field, c.value, c.temporal) for c in result["candidates"] if c.field.startswith("vitals.")}
    assert ("vitals.systolic", 128.0, "current") in vitals and ("vitals.heart_rate", 88.0, "current") in vitals
    assert ("vitals.systolic", 150.0, "reported") in {(c.field, c.value, c.temporal) for c in run("BP was 150/95 last month")[0]["candidates"]}


def test_bare_age_after_subject_is_flagged_and_sex_not_inferred_from_pronoun():
    result, found = run("She is 62, has hypertension.")
    age = next(c for c in result["candidates"] if c.field == "age")
    assert age.value == 62 and age.needs_review
    assert not any(c.field == "gender" for c in result["candidates"])
    assert not any(c.field == "age" for c in run("He is 45 kg")[0]["candidates"])


def test_vitals_never_inferred_from_symptoms_and_missing_never_assumed(client):
    body = analyse(client, "I have high fever and breathlessness.")
    assert not any(row["field"].startswith("vitals.") for row in body["fields"])
    missing = {item["field"] for item in body["not_found"]}
    assert {"vitals.temperature", "vitals.spo2", "age"} <= missing


def test_missing_patient_information_reported(client):
    body = analyse(client, "")
    assert body["fields"] == [] and len(body["not_found"]) >= 10


def test_conflict_with_form_is_never_overwritten(client):
    body = analyse(client, "Patient is 52 years old, female.", current={"age": "45", "gender": "female"},
                   verified=["age"])
    rows = {row["field"]: row for row in body["fields"]}
    assert rows["age"]["status"] == "conflict" and rows["age"]["current"] == "45" and rows["age"]["value"] == "52"
    assert rows["gender"]["status"] == "matches"


def test_conflict_between_sources(client):
    body = client.post("/api/intake/extract", json={"sources": [
        {"source": "voice", "text": "45 years old male"}, {"source": "manual", "text": "Age: 54"}]}).json()
    age = next(row for row in body["fields"] if row["field"] == "age")
    assert age["status"] == "conflict" and {o["value"] for o in age["options"]} == {"45", "54"}


def test_list_fields_merge_as_addition(client):
    body = analyse(client, "Known case of hypertension and asthma.", current={"conditions": "Hypertension"})
    row = next(row for row in body["fields"] if row["field"] == "conditions")
    assert row["status"] == "addition" and row["value"] == "Hypertension; Asthma"


def test_medication_and_allergy_extraction():
    _, found = run("Taking metformin 500 mg and Tab. Telma 40 mg. Allergic to penicillin.")
    assert ("medications", "Metformin 500 mg") in found and ("medications", "Telmisartan 40 mg") in found  # brand "Telma" → generic, dose kept
    assert ("allergies", "Penicillin") in found
    _, none = run("No known allergies. Not on any medication.")
    assert ("allergies", "No known allergies (reported)") in none and ("medications", "None reported") in none


def test_condition_duration_not_mistaken_for_complaint_duration():
    _, found = run("Diabetic for 10 years.")
    assert not any(field == "duration_hours" for field, _ in found)


def test_hindi_and_telugu_spoken_numbers_flagged_for_review():
    result, found = run("मेरी उम्र साठ साल है. मुझे दो दिन से बुखार है.", "voice")
    assert ("age", "60") in found and ("duration_hours", "48") in found
    assert all(c.needs_review for c in result["candidates"] if c.field in ("age", "duration_hours"))
    _, telugu = run("నా వయస్సు ముప్పై ఐదు సంవత్సరాలు. నాకు మూడు రోజులుగా జ్వరం ఉంది.", "voice")
    assert ("age", "35") in telugu and ("duration_hours", "72") in telugu


def test_extraction_surfaces_emergency_immediately(client):
    body = analyse(client, "He is unresponsive and not responding since 10 minutes.", source="voice")
    assert body["emergency"]["emergency"] is True and body["emergency"]["includes_unverified"] is True


def test_questions_skip_answered_and_irrelevant(client):
    first = client.post("/api/intake/questions", json={"values": {}, "language": "te"}).json()
    ids = [q["id"] for q in first["questions"]]
    assert ids[0] == "complaint" and "duration" not in ids and "age_months" not in ids
    assert first["questions"][0]["text"] == "ఈరోజు ముఖ్యమైన సమస్య ఏమిటి?"
    later = client.post("/api/intake/questions", json={
        "values": {"complaint": "Fever", "age": "40", "gender": "male", "vitals": {"spo2": "97"}},
        "done": ["allergies"]}).json()
    ids = [q["id"] for q in later["questions"]]
    assert "complaint" not in ids and "pregnant" not in ids and "allergies" not in ids and "vitals" not in ids
    assert "duration" in ids and later["progress"]["done"] >= 4


def test_questions_never_delay_emergency(client):
    body = client.post("/api/intake/questions", json={"values": {"complaint": "unconscious, not responding"}}).json()
    assert body["emergency"]["emergency"] is True and body["questions"]


def test_provenance_recorded_without_values(app, client):
    from backend.app.models import IntakeFieldSource
    response = client.post("/api/patients", json={
        "name": "Fictional Voice", "age": 45, "complaint": "Stomach pain",
        "provenance": [{"field": "age", "source": "voice", "status": "accepted", "confidence": 0.91},
                       {"field": "complaint", "source": "voice", "status": "edited"}]})
    assert response.status_code == 201
    with app.state.session_factory() as db:
        rows = db.query(IntakeFieldSource).all()
        assert {(r.field, r.source, r.status) for r in rows} == {("age", "voice", "accepted"), ("complaint", "voice", "edited")}
    bad = client.post("/api/patients", json={"name": "X", "age": 3, "provenance": [{"field": "age", "source": "magic", "status": "accepted"}]})
    assert bad.status_code == 422
