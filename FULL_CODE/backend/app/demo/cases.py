VITALS = {
    "systolic": 119, "diastolic": 77, "heart_rate": 76,
    "respiratory_rate": 17, "temperature": 36.9, "spo2": 98,
}


def case(key, title, description, name, complaint, *, age=34, language="en", severity=3, hours=24, vitals=None, scenario=None):
    return {
        "key": key, "title": title, "description": description,
        "data": {
            "name": name, "age": age, "gender": "unspecified", "language": language, "complaint": complaint,
            "duration_hours": hours, "severity": severity, "vitals": VITALS.copy() if vitals is None else vitals,
            "demo_scenario": scenario,
        },
    }


CASES = [
    case("emergency", "Illustrative emergency", "Independent critical oxygen rule and Level 1 escalation.",
         "Aarav Rao", "Chest pain and difficulty breathing.", age=55, severity=9, hours=1,
         vitals={"systolic": 85, "diastolic": 55, "spo2": 83}),
    case("routine", "Routine complaint", "Official model recommendation and nurse approval.",
         "Neha Sharma", "I have an itchy rash on my arm.", hours=48, severity=2),
    case("telugu", "Telugu complaint", "Review symptoms extracted from Telugu text.",
         "Kavya Reddy", "నాకు గొంతు నొప్పి మరియు దగ్గు ఉంది.", language="te", hours=36),
    case("hindi", "Hindi complaint", "Review symptoms extracted from Hindi text.",
         "Rohan Patel", "मेरे पेट में दर्द है और उल्टी हो रही है।", language="hi", hours=9, severity=5),
    case("ambiguous", "Ambiguous complaint", "Abstain and request a nurse assessment.",
         "Sara Das", "doctor ko dikhana hai", vitals={}),
    case("missing", "Unavailable vital signs", "Assess from the complaint and remaining readings.",
         "Meera Iyer", "I have a headache.", vitals={**VITALS, "spo2": None, "unavailable": ["spo2"]}),
    case("override", "Emergency rule override", "Emergency rules supersede a simulated Level 5 model result.",
         "Arjun Kumar", "I have crushing chest pain and shortness of breath.", age=61, severity=9, hours=1,
         vitals={**VITALS, "systolic": 85, "diastolic": 55, "spo2": 83}, scenario="emergency_override"),
    case("offline", "Model unavailable", "Emergency checks run while the classifier abstains.",
         "Priya Singh", "I have a runny nose and sore throat.", scenario="model_unavailable"),
]

CASES.extend([
    case("flags", "Multiple red flags", "Level 2 and emergency routing.", "Demo A", "Snakebite and slurred speech."),
    case("infant", "Infant fever", "Two months old with a recorded fever.", "Demo B", "", age=0, vitals={"temperature":38}),
    case("pregnant", "Pregnancy blood pressure", "Severe-range recorded blood pressure.", "Demo C", "Routine check", vitals={"systolic":160,"diastolic":100}),
])
CASES[-2]["data"]["age_months"] = 2
CASES[-1]["data"].update(pregnant="Y",gender="female")
