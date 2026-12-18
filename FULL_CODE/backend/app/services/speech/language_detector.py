"""Spoken-language selection restricted to the languages this OPD supports.

Whisper scores ~100 languages. We keep only English, Hindi and Telugu and renormalise, so a
Telugu speaker is never transcribed as, e.g., Kannada. A transcript is reported as "mixed"
when it combines scripts, or Latin-script English with romanised Hindi/Telugu words.
"""
import re

from backend.app.services.assessments.language import detect_language, normalize

SUPPORTED = ("en", "hi", "te")
ROMANISED = {
    "hi": {"mujhe", "mera", "meri", "hai", "hain", "nahi", "nahin", "dard", "bukhar", "khansi", "pet", "kal", "se",
           "mein", "saal", "din", "ulti", "chakkar", "sugar", "bahut", "thoda", "raha", "rahi"},
    "te": {"naaku", "naku", "undi", "ledu", "noppi", "jwaram", "daggu", "kadupu", "roju", "rojulu", "kuda",
           "vayasu", "vaanti", "tala", "nundi"},
}
ENGLISH = {"the", "and", "i", "have", "is", "pain", "fever", "since", "also", "am", "my", "for", "days", "with",
           "not", "years", "old", "vomiting", "headache", "cough", "stomach"}


def choose(probabilities: list[tuple[str, float]], selected: str) -> dict:
    if selected in SUPPORTED:
        return {"language": selected, "probability": None, "candidates": [], "basis": "selected"}
    scores = {code: prob for code, prob in probabilities if code in SUPPORTED}
    total = sum(scores.values())
    if not total:
        return {"language": None, "probability": None, "candidates": [], "basis": "undetermined"}
    ranked = sorted(((code, prob / total) for code, prob in scores.items()), key=lambda item: -item[1])
    return {"language": ranked[0][0], "probability": round(ranked[0][1], 3),
            "candidates": [{"language": code, "probability": round(p, 3)} for code, p in ranked],
            "basis": "detected"}


def is_mixed(text: str) -> bool:
    if detect_language(text, "auto") == "mixed":
        return True
    scripts = {name for name, pattern in (("latin", r"[A-Za-z]"), ("devanagari", r"[\u0900-\u097F]"),
                                          ("telugu", r"[\u0C00-\u0C7F]")) if re.search(pattern, text)}
    if len(scripts) > 1:
        return True
    words = set(normalize(text).split())
    english = len(words & ENGLISH)
    return english >= 2 and any(len(words & marker) >= 2 for marker in ROMANISED.values())


# Whisper often writes Telugu speech in Devanagari when it guesses Hindi. These are Telugu
# function words / common intake words as they appear when transliterated into Devanagari.
TELUGU_IN_DEVANAGARI = {
    "नाकु", "नाकू", "उन्दी", "उंदी", "उन्दि", "लेदु", "लेदू", "नोप्पी", "नोप्पि", "मरियु", "मरियू", "रोजुलुगा",
    "रोजिलुगा", "सम्वत्सरालु", "सम्मत्सरालू", "संवत्सरालु", "वयस्सु", "मयस्सु", "ज्वरं", "तलनोप्पी", "कडुपु",
    "दग्गु", "नुंडि", "नुन्डी", "कूडा", "चाला",
}


def looks_like_telugu(text: str) -> bool:
    words = set(normalize(text).split())
    return len(words & {normalize(w) for w in TELUGU_IN_DEVANAGARI}) >= 2
