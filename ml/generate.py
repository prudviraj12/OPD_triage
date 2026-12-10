import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_DATA = Path("data/demo/patients.csv")

# Each profile has fictional reference labels and deliberately overlapping measurements.
PROFILES = [
    ((1, 2), "Emergency Medicine", (88, 58, 115, 28, 37.0, 89), 8, 2, (
        "Chest pain and difficulty breathing.", "ఛాతీలో నొప్పి, శ్వాస తీసుకోవడంలో ఇబ్బంది.",
        "सीने में दर्द और सांस लेने में दिक्कत।", "Naaku chest lo noppi undi, hard to breathe.")),
    ((1, 2), "Emergency Medicine", (99, 62, 114, 23, 36.6, 95), 9, 1, (
        "Severe bleeding. I feel dizzy.", "తీవ్ర రక్తస్రావం ఉంది.", "बहुत खून बह रहा है।", "Bahut khoon beh raha.")),
    ((1, 2, 2), "Pulmonology", (117, 76, 108, 25, 37.8, 92), 7, 7, (
        "Shortness of breath and coughing.", "శ్వాస తీసుకోవడంలో ఇబ్బంది, దగ్గు.",
        "सांस लेने में दिक्कत और खांसी।", "Saans lene mein dikkat aur khansi.")),
    ((2, 3, 3), "Cardiology", (136, 83, 95, 18, 36.8, 97), 6, 8, (
        "I have chest pain when walking.", "నాకు ఛాతీలో నొప్పిగా ఉంది.",
        "मेरे सीने में दर्द हो रहा है।", "Naaku chest lo noppi undi.")),
    ((3, 3, 4), "General Medicine", (121, 78, 91, 19, 38.6, 97), 5, 24, (
        "I have fever and headache.", "జ్వరం మరియు తలనొప్పి.", "बुखार और सिरदर्द है।", "Jwaram and talanoppi.")),
    ((3, 3, 4), "Gastroenterology", (115, 74, 89, 18, 37.2, 98), 5, 10, (
        "Abdominal pain and vomiting.", "కడుపు నొప్పి మరియు వాంతులు.",
        "मेरे पेट में दर्द है और उल्टी हो रही है।", "Kadupu noppi and vaantulu.")),
    ((4, 4, 5), "Ear, Nose & Throat", (119, 77, 77, 17, 37.1, 98), 3, 36, (
        "Sore throat and cough.", "నాకు గొంతు నొప్పి మరియు దగ్గు ఉంది.",
        "गले में दर्द और खांसी।", "Gonthu noppi and daggu.")),
    ((4, 4, 4, 5), "Dermatology", (119, 77, 76, 17, 36.9, 98), 2, 48, (
        "I have an itchy rash on my arm.", "దురద మరియు దద్దుర్లు.", "त्वचा पर दाने और खुजली।", "Khujli on the arm.")),
    ((3, 4, 4, 5), "Orthopaedics", (122, 78, 78, 17, 36.8, 98), 3, 52, (
        "I have knee pain.", "మోకాలి నొప్పి.", "घुटने में दर्द।", "Keella noppi.")),
    ((5, 5, 5, 4), "Ear, Nose & Throat", (117, 76, 73, 16, 36.8, 98), 1, 20, (
        "I have a runny nose.", "ముక్కు కారుతోంది.", "नाक बह रही है।", "Naak beh rahi hai.")),
    ((5, 4, 3), "General Medicine", (120, 76, 78, 17, 36.9, 98), 3, 24, (
        "I am not feeling well.", "నాకు బాగాలేదు.", "मुझे अच्छा नहीं लग रहा।", "Naaku baaga ledu.")),
]


def generate(count: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for number in range(count):
        levels, department, centers, severity, hours, complaints = PROFILES[rng.integers(len(PROFILES))]
        language_index = int(rng.choice(4, p=(0.45, 0.23, 0.22, 0.10)))
        language = ("en", "te", "hi", "auto")[language_index]
        systolic, diastolic, pulse, respiration, temperature, oxygen = rng.normal(centers, [10, 7, 10, 3, 0.4, 1.5])
        row = {
            "record_id": f"SYN-V{number+1:06d}", "patient_id": f"SYN-P{number+1:06d}",
            "data_scope": "development-only synthetic",
            "age": int(rng.integers(18, 86)), "gender": str(rng.choice(["female", "male", "unspecified"])),
            "language": language, "complaint": complaints[language_index],
            "severity": int(np.clip(round(rng.normal(severity, 1.1)), 0, 10)),
            "duration_hours": round(max(0.25, hours * rng.lognormal(0, 0.38)), 2),
            "systolic": round(max(50, systolic)), "diastolic": round(min(systolic - 5, max(25, diastolic))),
            "heart_rate": round(max(40, pulse)), "respiratory_rate": round(max(8, respiration)),
            "temperature": round(temperature, 1), "spo2": round(float(np.clip(oxygen, 78, 100)), 1),
            "history": "Fictional previous OPD visit" if rng.random() < 0.26 else "",
            "conditions": "Fictional history of hypertension" if rng.random() < 0.15 else "",
            "medications": "Fictional regular medicine recorded" if rng.random() < 0.15 else "",
            "allergies": "Fictional allergy recorded" if rng.random() < 0.12 else "",
            "unavailable": "", "triage": int(rng.choice(levels)), "department": department,
        }
        if rng.random() < 0.06:
            field = str(rng.choice(["spo2", "heart_rate", "temperature", "respiratory_rate"]))
            row[field] = None
            row["unavailable"] = field
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate fictional OPD development records.")
    parser.add_argument("--count", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=1887)
    parser.add_argument("--output", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    generate(args.count, args.seed).to_csv(args.output, index=False, encoding="utf-8")
    print(f"Generated {args.count} development-only synthetic records in {args.output}.")


if __name__ == "__main__":
    main()
