"""Measure the AI-assisted intake on this machine. REAL inference, synthetic data only.

    ..\\.venv\\Scripts\\python.exe -m scripts.evaluation.benchmark_intake [--cpu] [--repeats 3]

Measures: speech model load time and memory, transcription latency per clip (warm),
OCR latency per document, rule-based extraction accuracy on a labelled synthetic set,
emergency request → nurse board latency through the real API (temporary SQLite), and
the machine time of an assisted intake (transcribe + extract). It does NOT measure human
time, correction rates in real use, or clinical accuracy: those need a supervised study.
Results are written to .opd/benchmarks/intake.json.
"""
import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

from backend.app.core.config import ROOT, WORK

AUDIO = ROOT / "tests" / "fixtures" / "audio"
CLIPS = {"en_intake": "en", "hi_intake": "hi", "te_intake": "te", "mixed_hinglish": "auto"}

# Labelled synthetic statements: text → fields that must be proposed (value compared as text)
# and fields that must NOT be proposed (negation, family/past history, historical vitals).
LABELLED = [
    ("Patient is 45 years old, male, diabetic, complaining of stomach pain since yesterday.",
     {"age": "45", "gender": "male", "conditions": "Diabetes"}, []),
    # Sex is not inferred from pronouns ("she"), so no gender is expected here.
    ("She is 62, has hypertension and takes amlodipine 5 mg daily. Allergic to penicillin.",
     {"age": "62", "conditions": "Hypertension", "medications": "Amlodipine 5 mg",
      "allergies": "Penicillin"}, []),
    ("No chest pain. No fever. Headache for 2 days, severity 6 out of 10.",
     {"duration_hours": "48", "severity": "6"}, ["conditions"]),
    ("Father had a heart attack. Patient denies diabetes.", {}, ["conditions"]),
    ("Previous BP was 150/95 last month.", {}, ["vitals.systolic", "vitals.diastolic"]),
    ("BP now 128/82, pulse 88, temperature 38.2 C, SpO2 96%.",
     {"vitals.systolic": "128", "vitals.diastolic": "82", "vitals.heart_rate": "88",
      "vitals.temperature": "38.2", "vitals.spo2": "96"}, []),
    ("Known asthmatic on salbutamol inhaler. No known drug allergies.",
     {"conditions": "Asthma", "allergies": "No known allergies (reported)"}, []),
    ("30 year old woman, 7 months pregnant, vomiting since this morning.",
     {"age": "30", "gender": "female", "pregnant": "Y"}, []),
    ("मेरी उम्र 60 साल है। मुझे दो दिन से बुखार है। सीने में दर्द नहीं है।", {"age": "60", "duration_hours": "48"}, []),
    ("నా వయస్సు 35 సంవత్సరాలు. నాకు మూడు రోజులుగా జ్వరం ఉంది.", {"age": "35", "duration_hours": "72"}, []),
    ("Takes metformin 500 mg twice daily and atorvastatin. History of stroke in 2019.",
     {"medications": "Metformin 500 mg"}, []),
    ("Patient is unsure about allergies.", {}, ["allergies"]),
]


def rss_mb() -> float | None:
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / 2**20, 1)
    except ImportError:
        return None


def summary(values: list[float]) -> dict:
    return {"n": len(values), "median_ms": round(statistics.median(values), 1), "min_ms": round(min(values), 1),
            "max_ms": round(max(values), 1)}


def speech(device: str | None, repeats: int) -> dict:
    from backend.app.services.intake import assistant, entity_extractor
    from backend.app.services.speech.transcriber import Transcriber
    before = rss_mb()
    transcriber = Transcriber(device=device)
    started = time.perf_counter()
    transcriber.warmup()
    load_ms = (time.perf_counter() - started) * 1000
    status = transcriber.status()
    if not status["loaded"]:
        return {"available": False, "reason": status["reason"]}
    result = {"available": True, "device": status["device"], "compute_type": status["compute_type"],
              "model": status["model"], "load_ms": round(load_ms), "rss_before_mb": before, "rss_after_load_mb": rss_mb(),
              "clips": {}}
    for clip, language in CLIPS.items():
        data = (AUDIO / f"{clip}.webm").read_bytes()
        transcriber.transcribe(data, language)  # warm-up run, not timed
        times, pipeline, output = [], [], None
        for _ in range(repeats):
            started = time.perf_counter()
            output = transcriber.transcribe(data, language)
            middle = time.perf_counter()
            entity_extractor.extract([entity_extractor.SourceText("voice", output["text"])])
            times.append((middle - started) * 1000)
            pipeline.append((time.perf_counter() - started) * 1000)
        result["clips"][clip] = {"audio_seconds": output["duration_seconds"], "language_selected": language,
                                 "language_detected": output["language"], "transcribe": summary(times),
                                 "transcribe_plus_extract": summary(pipeline),
                                 "real_time_factor": round(statistics.median(times) / 1000 / output["duration_seconds"], 3),
                                 "text": output["text"]}
    result["rss_peak_mb"] = rss_mb()
    del assistant
    return result


def ocr(repeats: int) -> dict:
    from backend.app.services.ocr.document_reader import DocumentReader
    from tests.fixtures import documents
    reader = DocumentReader()
    status = reader.status()
    if not status["available"]:
        return {"available": False, "reason": status["reason"]}
    samples = {"printed_prescription_png": documents.prescription_png(), "skewed_photo_jpeg": documents.skewed_jpeg(),
               "upside_down_png": documents.upside_down_png(), "blurred_png": documents.blurred_png(),
               "text_pdf": documents.text_pdf(), "scanned_pdf": documents.scanned_pdf()}
    result = {"available": True, "documents": {}}
    for name, data in samples.items():
        reader.read(data, "eng")
        times, output = [], None
        for _ in range(repeats):
            started = time.perf_counter()
            output = reader.read(data, "eng")
            times.append((time.perf_counter() - started) * 1000)
        confidences = [(page.get("quality") or {}).get("mean_confidence") for page in output["pages"]]
        confidences = [value for value in confidences if value is not None]
        result["documents"][name] = {**summary(times), "pages": len(output["pages"]), "unreadable": output["unreadable"],
                                     "mean_confidence": round(statistics.mean(confidences), 3) if confidences else None,
                                     "warnings": output["warnings"]}
    result["rss_after_ocr_mb"] = rss_mb()
    return result


def extraction() -> dict:
    from backend.app.services.intake import entity_extractor, field_mapper
    expected_total = found = wrong = 0
    forbidden_total = forbidden_hits = 0
    misses, errors, times = [], [], []
    for text, expected, forbidden in LABELLED:
        started = time.perf_counter()
        candidates = entity_extractor.extract([entity_extractor.SourceText("voice", text)], date(2026, 12, 1))["candidates"]
        proposals = field_mapper.map_fields(candidates)["proposals"]
        times.append((time.perf_counter() - started) * 1000)
        for field, value in expected.items():
            expected_total += 1
            got = proposals.get(field)
            if got is None:
                misses.append({"text": text, "field": field, "expected": value})
            elif value.casefold() in str(got["value"]).casefold():
                found += 1
            else:
                wrong += 1
                errors.append({"text": text, "field": field, "expected": value, "got": got["value"]})
        for field in forbidden:
            forbidden_total += 1
            if field in proposals:
                forbidden_hits += 1
                errors.append({"text": text, "field": field, "expected": "(no current value)", "got": proposals[field]["value"]})
    return {"statements": len(LABELLED), "expected_fields": expected_total, "correct": found, "wrong_value": wrong,
            "missed": len(misses), "field_recall": round(found / expected_total, 3),
            "false_current_values": f"{forbidden_hits}/{forbidden_total}",
            "latency": summary(times), "misses": misses, "errors": errors,
            "note": "Synthetic, author-written statements; not a clinical validation set."}


def emergency(repeats: int) -> dict:
    import secrets

    from fastapi.testclient import TestClient

    from backend.app.core.config import Settings
    from backend.app.database import Base
    from backend.app.demo.seed import DEMO_USER, seed_catalog
    DEMO_PASSWORD = secrets.token_urlsafe(16)  # benchmark-only account in a temporary database
    from backend.app.core.security import PASSWORDS
    from backend.app.main import create_app
    from backend.app.models import User
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        settings = replace(Settings.from_env(), database_url=f"sqlite:///{Path(folder, 'bench.sqlite3').as_posix()}",
                           ai_warmup=False)
        app = create_app(settings)
        Base.metadata.create_all(app.state.engine)
        with app.state.session_factory.begin() as db:
            seed_catalog(db, app.state.rules.emergency_department)
            db.add(User(username=DEMO_USER, display_name="Bench Nurse", role="nurse", password_hash=PASSWORDS.hash(DEMO_PASSWORD)))
        with TestClient(app) as nurse, TestClient(app) as patient:
            nurse.post("/api/auth/login", json={"username": DEMO_USER, "password": DEMO_PASSWORD})
            raise_ms, visible_ms, portal_ms = [], [], []
            for index in range(repeats):
                started = time.perf_counter()
                response = nurse.post("/api/emergency/requests", json={"conditions": ["unconscious"], "location": f"Bench {index}",
                                                                      "request_key": f"00000000-0000-4000-8000-{index:012d}"})
                raise_ms.append((time.perf_counter() - started) * 1000)
                reference = response.json()["request"]["reference"]
                feed = nurse.get("/api/emergency/requests").json()
                visible_ms.append((time.perf_counter() - started) * 1000)
                assert any(item["reference"] == reference for item in feed["items"])
                nurse.post(f"/api/emergency/requests/{reference}/resolve", json={"resolution": "no_assistance_needed"})
            patient.post("/api/check-in/session")
            started = time.perf_counter()
            assert patient.post("/api/check-in/emergency", json={"conditions": []}).status_code in (200, 201)
            portal_ms.append((time.perf_counter() - started) * 1000)
        app.state.engine.dispose()
    return {"nurse_raise": summary(raise_ms), "raise_to_visible_in_feed": summary(visible_ms),
            "patient_button": summary(portal_ms),
            "note": "In-process API latency on SQLite. The browser board polls every 3 s, so on-screen delivery adds up to 3 s."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cpu", action="store_true", help="force CPU speech inference")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--skip-speech", action="store_true")
    args = parser.parse_args()
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    report = {"measured_at": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": {
        "platform": platform.platform(), "processor": platform.processor(), "python": sys.version.split()[0]}}
    report["extraction"] = extraction()
    report["emergency"] = emergency(max(5, args.repeats))
    report["ocr"] = ocr(args.repeats)
    if not args.skip_speech:
        report["speech"] = speech("cpu" if args.cpu else None, args.repeats)
    target = WORK / "benchmarks" / ("intake-cpu.json" if args.cpu else "intake.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nSaved to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
