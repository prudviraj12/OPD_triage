"""Shared information extraction for voice transcripts, OCR text, typed complaints and history.

Approach (transparent and auditable, no generative model):
* clause segmentation that keeps decimal points and blood-pressure slashes intact;
* dictionary matching (``terminology``) on normalised tokens, with fuzzy matching only for
  speech/OCR variants and always flagged for review;
* context per match: negation (before, or after for Hindi/Telugu), family history, past
  history and reported/historical measurements;
* the existing multilingual symptom lexicon (``services.language.lexicon_extract``) for
  symptoms, so symptom vocabulary stays in one place.

Rules that protect patients: nothing is invented, missing information is reported as
missing (never assumed normal), vital signs are never inferred from symptoms, and any
measurement from a document or described in the past is "historical" and never proposed
as a current reading.
"""
import re
import unicodedata
from dataclasses import dataclass, field as dataclass_field
from datetime import date
from difflib import SequenceMatcher, get_close_matches

from backend.app.services.assessments.language import (
    LABELS as SYMPTOM_LABELS,
    PHRASES as SYMPTOM_PHRASES,
    lexicon_extract,
    normalize,
)
from . import terminology as terms
from .validators import PLAUSIBLE, parse_date, plausible, temperature_celsius

SOURCES = ("voice", "ocr", "manual", "history", "device", "question")
# Periods split clauses except in decimals ("38.5"), single-letter initials ("D.O.B.") and
# prescription/record abbreviations ("Tab.", "Dr.", "No.").
_ABBREVIATIONS = "".join(rf"(?<!\b{a})" for a in ("tab", "cap", "inj", "syp", "dr", "no", "mr", "mrs", "pt", "dt", "sr"))
SEPARATORS = re.compile(
    r"(?i)[,;!?\n।|]+|(?<!\d)(?<!\b\w)" + _ABBREVIATIONS + r"\.(?!\d)|(?<=\d)\.(?!\d)|"
    r"\s(?:but|however|although|whereas|and i|and now|and suddenly|and also)\s|(?:लेकिन|मगर|కానీ|కాని)"
)
AFTER_NEGATION = ("नहीं", "नही", "ना", "nahi", "nahin", "లేదు", "లేవు", "ledu", "levu", "కాదు", "absent", "denied")


@dataclass(slots=True)
class SourceText:
    source: str
    text: str
    spans: list[tuple[int, int, float]] = dataclass_field(default_factory=list)  # char span → model confidence
    document_date: date | None = None
    edited: bool = False


@dataclass(slots=True)
class Candidate:
    field: str
    value: object
    display: str
    source: str
    evidence: str
    confidence: float | None = None
    temporal: str | None = None  # current | historical | reported
    needs_review: bool = False
    notes: list[str] = dataclass_field(default_factory=list)
    context: str = "present"  # present | negated | family | past

    def as_dict(self) -> dict:
        return {"field": self.field, "value": self.value, "display": self.display, "source": self.source,
                "evidence": self.evidence, "confidence": self.confidence, "temporal": self.temporal,
                "needs_review": self.needs_review, "notes": self.notes, "context": self.context}


@dataclass(slots=True)
class Clause:
    text: str
    start: int
    end: int
    tokens: list[str]
    low: str  # NFKC + casefold, punctuation kept (for numeric patterns)


def _norm_tokens(phrases) -> list[tuple[str, tuple[str, ...]]]:
    return [(p, tuple(normalize(p).split())) for p in phrases if normalize(p)]


CONDITION_INDEX = {name: _norm_tokens(p) for name, p in terms.CONDITIONS.items()}
MEDICATION_INDEX = {name: _norm_tokens(p) for name, p in terms.MEDICATIONS.items()}
MEDICATION_WORDS = {phrase: name for name, entries in MEDICATION_INDEX.items() for phrase, _ in entries}
NEGATION_INDEX = _norm_tokens(terms.NEGATION)
PAST_INDEX = _norm_tokens(terms.PAST)
FAMILY_INDEX = _norm_tokens(terms.FAMILY)
REPORTED_INDEX = _norm_tokens(terms.REPORTED)
CURRENT_CUES = re.compile(r"known case of|\bk/?c/?o\b|\bkco\b|diagnosed with|on treatment for|suffering from")


def clauses(text: str) -> list[Clause]:
    found, position = [], 0
    for match in [*SEPARATORS.finditer(text), None]:
        end = match.start() if match else len(text)
        piece = text[position:end]
        if piece.strip():
            offset = position + len(piece) - len(piece.lstrip())
            stripped = piece.strip()
            low = unicodedata.normalize("NFKC", stripped).casefold()
            found.append(Clause(stripped, offset, offset + len(stripped), normalize(stripped).split(), low))
        position = match.end() if match else len(text)
    return found


def find(tokens: list[str], phrase: tuple[str, ...]) -> list[int]:
    size = len(phrase)
    return [i for i in range(len(tokens) - size + 1) if tuple(tokens[i:i + size]) == phrase]


def contains(tokens: list[str], index) -> bool:
    return any(find(tokens, phrase) for _, phrase in index)


def context_of(tokens: list[str], start: int, end: int) -> str:
    before = tokens[max(0, start - 6):start]
    after = tokens[end:end + 4]
    if contains(before, NEGATION_INDEX) or (after and any(
            " ".join(after).startswith(normalize(term)) for term in AFTER_NEGATION)):
        return "negated"
    if contains(before, FAMILY_INDEX) or contains(after, FAMILY_INDEX):
        return "family"
    if contains(before, PAST_INDEX) or any(" ".join(after).startswith(c) for c in ("years ago", "in the past")):
        return "past"
    return "present"


def ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def fuzzy_token(token: str, options, cutoff: float):
    best = max(options, key=lambda option: ratio(token, option), default=None)
    return best if best is not None and ratio(token, best) >= cutoff else None


def number_before(tokens: list[str], index: int) -> tuple[int | None, bool]:
    """Number ending just before tokens[index]: digits, or Hindi/Telugu/English number words.
    Returns (value, from_words)."""
    if index <= 0:
        return None, False
    previous = tokens[index - 1]
    if previous.isdigit():
        return int(previous), False
    if previous in terms.HINDI_NUMBERS:
        return terms.HINDI_NUMBERS[previous], True
    if previous in terms.ENGLISH_NUMBERS:
        return terms.ENGLISH_NUMBERS[previous], True
    unit = fuzzy_token(previous, terms.TELUGU_UNITS, 0.75)
    tens_index = index - 2 if unit else index - 1
    tens = fuzzy_token(tokens[tens_index], terms.TELUGU_TENS, 0.75) if tens_index >= 0 else None
    if unit and tens:
        return terms.TELUGU_TENS[tens] + terms.TELUGU_UNITS[unit], True
    if unit:
        return terms.TELUGU_UNITS[unit], True
    if tens:
        return terms.TELUGU_TENS[tens], True
    return None, False


# Words allowed between a vital-sign name and its value ("BP now 128/82", "pulse currently 88").
# Time words are still read by temporal() to separate current from earlier readings.
LINK = (r"\s*(?:(?:is|was|of|reading|now|currently|today|measured|recorded|noted|at|"
        r"right now|this morning|on arrival|:|-|=)\s*){0,3}")


class Extractor:
    def __init__(self, item: SourceText, today: date):
        self.item, self.today = item, today
        self.out: list[Candidate] = []
        self.statements: list[dict] = []
        self.symptoms: list[dict] = []

    # -- helpers -----------------------------------------------------------------------
    def confidence(self, clause: Clause) -> float | None:
        values = [conf for start, end, conf in self.item.spans if start < clause.end and end > clause.start]
        return round(min(values), 3) if values and not self.item.edited else None

    def add(self, clause: Clause, field: str, value, display: str | None = None, **extra):
        candidate = Candidate(field, value, display or str(value), self.item.source, clause.text[:240],
                              self.confidence(clause), **extra)
        if self.item.source in ("ocr", "history"):
            candidate.needs_review = True
        self.out.append(candidate)
        return candidate

    def statement(self, clause: Clause, kind: str, label: str):
        self.statements.append({"kind": kind, "label": label, "source": self.item.source,
                                "evidence": clause.text[:240]})

    def temporal(self, clause: Clause) -> str:
        if self.item.source in ("ocr", "history"):
            return "historical"
        return "reported" if contains(clause.tokens, REPORTED_INDEX) else "current"

    # -- field extractors ----------------------------------------------------------------
    def demographics(self, clause: Clause):
        tokens, low = clause.tokens, clause.low
        has_cue = any(fuzzy_token(token, [normalize(c) for c in terms.AGE_CUES], 0.74) for token in tokens)
        age_units = [normalize(u) for u in terms.AGE_UNITS]
        for index, token in enumerate(tokens):
            unit = token if token in age_units else fuzzy_token(token, age_units, 0.72) if len(token) > 4 else None
            if not unit:
                continue
            after = tokens[index + 1:index + 3]
            if after and after[0] in ("se", "से", "నుండి", "nundi", "ago", "back"):
                continue  # duration, not age
            if not (has_cue or (after and after[0] in ("old", "का", "की", "ka", "ki", "aged"))):
                continue
            value, words = number_before(tokens, index)
            if value is not None and 0 <= value <= 125:
                candidate = self.add(clause, "age", value, f"{value} years")
                if words or unit != token:
                    candidate.needs_review = True
                    candidate.notes.append("Read from spoken or approximate words. Confirm the age.")
                break
        for match in re.finditer(r"\b(?:age|aged|उम्र|आयु)\s*[:\-=]?\s*(\d{1,3})\b", low):
            if not any(c.field == "age" for c in self.out):
                self.add(clause, "age", int(match.group(1)), f"{match.group(1)} years")
        # "She is 62," / "patient is 45." — a bare number right after the subject, nothing measured after it.
        for match in re.finditer(r"\b(?:he|she|patient|pt|the patient|they)\s+is\s+(\d{1,3})\s*(?=[,.;]|$|and\b)", low):
            if not any(c.field == "age" for c in self.out) and int(match.group(1)) <= 125:
                candidate = self.add(clause, "age", int(match.group(1)), f"{match.group(1)} years")
                candidate.needs_review = True
                candidate.notes.append("Age read from a number without 'years'. Confirm the age.")
        for match in re.finditer(r"\b(\d{1,2})\s*(?:months?|महीने|నెలల)\s*(?:old|का|की)", low):
            months = int(match.group(1))
            if months < 24:
                self.add(clause, "age_months", months, f"{months} months")
                if not any(c.field == "age" for c in self.out):
                    self.add(clause, "age", months // 12, f"{months // 12} years")
        for match in re.finditer(r"\b(\d{1,3})\s*(?:y|yrs?|years?)?\s*/\s*([mf])\b", low):
            if not any(c.field == "age" for c in self.out):
                self.add(clause, "age", int(match.group(1)), f"{match.group(1)} years")
            self.add(clause, "gender", "male" if match.group(2) == "m" else "female")
        for match in re.finditer(r"\b(?:sex|gender)\s*[:\-=]?\s*(male|female|m|f)\b", low):
            self.add(clause, "gender", "male" if match.group(1).startswith("m") else "female")
        if not contains(tokens, FAMILY_INDEX):
            for gender, words in terms.GENDER.items():
                for _, phrase in _norm_tokens(words):
                    if find(tokens, phrase):
                        self.add(clause, "gender", gender)
                        break
        for _, phrase in _norm_tokens(terms.PREGNANCY):
            hits = find(tokens, phrase)
            if hits and not contains(tokens, FAMILY_INDEX):
                state = context_of(tokens, hits[0], hits[0] + len(phrase))
                candidate = self.add(clause, "pregnant", "N" if state == "negated" else "Y",
                                     "Not pregnant" if state == "negated" else "Pregnant")
                weeks = re.search(r"(\d{1,2})\s*(?:weeks|wks)", low)
                if weeks and state != "negated":
                    candidate.notes.append(f"{weeks.group(1)} weeks stated")
                break
        name = re.search(r"(?:patient(?:'s)?\s*name|pt\.?\s*name|^name)\s*[:\-]\s*([A-Za-z][A-Za-z .']{1,60}?)"
                         r"(?=\s+(?:age|sex|gender|dob|date|uhid|id)\b|$)", clause.text, re.I)
        if name:
            self.add(clause, "name", name.group(1).strip(), needs_review=True)
        if self.item.source == "ocr":
            dated = re.search(r"\b(?:date|dated|dt|visit date|report date)\s*[:\-.]?\s*"
                              r"(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\d{1,2}\s+[a-z]{3,9}\s+\d{4})", low)
            if dated and not re.search(r"date of birth|\bdob\b", low[:dated.start() + 14]) and (
                    parsed := parse_date(dated.group(1))):
                self.add(clause, "document_date", parsed.isoformat(), parsed.strftime("%d %b %Y"))
        dob = re.search(r"(?:dob|d\.o\.b\.?|date of birth)\s*[:\-]?\s*(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\d{1,2}\s+[a-z]{3,9}\s+\d{4})", low)
        if dob and (parsed := parse_date(dob.group(1))):
            self.add(clause, "date_of_birth", parsed.isoformat(), parsed.strftime("%d %b %Y"), needs_review=True)

    def duration_and_severity(self, clause: Clause):
        tokens, low = clause.tokens, clause.low
        if any(c.field in ("conditions", "medications") and c.evidence == clause.text[:240] for c in self.out):
            return  # "diabetic for 10 years" is the duration of a condition, not of the complaint
        units = list(terms.DURATION_UNITS)
        for index, token in enumerate(tokens):
            unit = token if token in terms.DURATION_UNITS else (
                fuzzy_token(token, units, 0.8) if len(token) > 4 and not token.isascii() else None)
            if not unit:
                continue
            value, words = number_before(tokens, index)
            if value is None:
                continue
            before = tokens[max(0, index - 3):index - 1]
            after = tokens[index + 1:index + 2]
            framed = (any(t in ("for", "since", "past", "last", "from") for t in before) or
                      (after and after[0] in ("ago", "se", "से", "నుండి", "nundi", "back", "now")) or
                      unit.endswith("గా") or (token.endswith("గా") and token != unit))
            if not framed or (after and after[0] == "old"):
                continue
            hours = value * terms.DURATION_UNITS[unit]
            candidate = self.add(clause, "duration_hours", hours, f"{value} {unit}".strip() + f" ({hours:g} hours)")
            if words or unit != token:
                candidate.needs_review = True
                candidate.notes.append("Read from spoken or approximate words. Confirm the duration.")
            break
        else:
            if re.search(r"since yesterday|from yesterday|kal se|कल से|నిన్నటి నుండి|నిన్న నుండి|ninna nundi", low):
                candidate = self.add(clause, "duration_hours", 24, "Since yesterday (about 24 hours)")
                candidate.needs_review = True
                candidate.notes.append("Approximate: 'since yesterday' recorded as 24 hours. Adjust if known.")
        severity = re.search(r"(?:pain|severity|score)?\D{0,12}?\b(\d{1,2})\s*(?:/|out of|by)\s*10\b", low)
        if severity and int(severity.group(1)) <= 10 and not re.search(r"\b(?:bp|blood pressure)\b", low):
            self.add(clause, "severity", int(severity.group(1)), f"{severity.group(1)}/10")

    def conditions(self, clause: Clause):
        tokens = clause.tokens
        current = bool(CURRENT_CUES.search(clause.low))
        for name, phrases in CONDITION_INDEX.items():
            for phrase_text, phrase in sorted(phrases, key=lambda p: -len(p[1])):
                hits = find(tokens, phrase)
                if not hits:
                    continue
                state = context_of(tokens, hits[0], hits[0] + len(phrase))
                if state == "past" and current:
                    state = "present"
                if state == "negated":
                    self.statement(clause, "denied", f"Denies {name.lower()}")
                elif state == "family":
                    relation = next((t for t in tokens if any(t == p[0] for _, p in FAMILY_INDEX)), "family")
                    self.add(clause, "history", f"Family history: {name} ({relation})", context="family")
                elif state == "past" or name == "Stroke (previous)":
                    self.add(clause, "history", f"History of {name.replace(' (previous)', '').lower()}", context="past")
                else:
                    candidate = self.add(clause, "conditions", name)
                    if phrase_text in ("sugar hai", "sugar undi", "शुगर है", "షుగర్", "షుగర్ ఉంది", "sugar patient", "sugar problem"):
                        candidate.notes.append("Colloquial 'sugar' recorded as diabetes. Confirm with the patient.")
                        candidate.needs_review = True
                break

    def medications(self, clause: Clause):
        tokens, low = clause.tokens, clause.low
        if re.search(r"no (?:regular )?medic|not (?:on|taking) any (?:medic|medicine|tablets)|koi dawai nahi|"
                     r"कोई दवा नहीं|మందులు (?:ఏమీ )?వాడటం లేదు", low):
            self.add(clause, "medications", "None reported", "No current medicines (reported)")
            return
        seen = set()
        for name, phrases in MEDICATION_INDEX.items():
            for _, phrase in sorted(phrases, key=lambda p: -len(p[1])):
                hits = find(tokens, phrase)
                if not hits:
                    continue
                state = context_of(tokens, hits[0], hits[0] + len(phrase))
                stopped = re.search(r"\b(?:stopped|discontinued|was on|used to take)\b", low)
                if state == "negated":
                    self.statement(clause, "denied", f"Not taking {name}")
                elif state == "family":
                    pass
                elif stopped:
                    self.add(clause, "history", f"Previously took {name}", context="past")
                else:
                    dose = re.search(rf"{re.escape(phrase[-1])}\D{{0,3}}(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu|units)\b", low)
                    display = f"{name} {dose.group(1)} {dose.group(2)}" if dose else name
                    self.add(clause, "medications", display)
                seen.add(name)
                break
        # Prescription lines ("Tab. Xyz 500 mg"): names outside the dictionary are never auto-corrected.
        for match in re.finditer(r"\b(?:tab|tablet|cap|capsule|syp|syrup|inj|injection)\b\.?\s+([a-z][a-z\-]{2,})"
                                 r"(?:\s+(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu))?", low):
            word = match.group(1)
            if word in MEDICATION_WORDS and MEDICATION_WORDS[word] in seen:
                continue
            if word in MEDICATION_WORDS:
                continue
            dose = f" {match.group(2)} {match.group(3)}" if match.group(2) else ""
            close = get_close_matches(word, list(MEDICATION_WORDS), n=1, cutoff=0.75)
            if close:
                suggestion = MEDICATION_WORDS[close[0]]
                candidate = self.add(clause, "medications", f"{suggestion}{dose}", f"{suggestion}{dose} (check)")
                candidate.notes.append(f"Read as '{word}'. Closest known medicine: {suggestion}. Confirm the name.")
            else:
                candidate = self.add(clause, "medications", f"{word.capitalize()}{dose}")
                candidate.notes.append("Unrecognised medicine name. Check the spelling against the document.")
            candidate.needs_review = True

    def allergies(self, clause: Clause):
        low = clause.low
        if re.search(r"\bnkda\b|\bnka\b|no known (?:drug )?allerg|no allerg|not allergic|koi allergy nahi|"
                     r"कोई एलर्जी नहीं|అలెర్జీ లేదు|ఎలాంటి అలెర్జీ లేదు", low):
            self.add(clause, "allergies", "No known allergies (reported)")
            return
        patterns = (r"allergic to\s+([^\n]{2,60})", r"allerg(?:y|ies)\s*(?:to|:|-)\s*([^\n]{2,60})",
                    r"([a-z]{3,20})\s+allergy", r"(\S+)\s+से\s+एलर्जी", r"(\S+)\s*(?:కి|కు)?\s*అలెర్జీ")
        for pattern in patterns:
            match = re.search(pattern, low)
            if match:
                words = [w for w in re.split(r"[\s,]+", match.group(1).strip(" .:-")) if w][:4]
                words = [w for w in words if w not in ("and", "the", "a", "is", "are", "has", "have")]
                if words and words[0] not in ("no", "any", "known", "drug"):
                    candidate = self.add(clause, "allergies", " ".join(words).capitalize())
                    if words[0] not in terms.ALLERGENS and not words[0] in MEDICATION_WORDS:
                        candidate.needs_review = True
                    return

    def history(self, clause: Clause):
        low = clause.low
        for match in re.finditer(r"\b(?:h/o|history of|operated for|underwent|had (?:an? )?(?:surgery|operation) for)\s+"
                                 r"([a-z][a-z \-]{2,50})", low):
            text = match.group(1).strip()
            if not any(c.field == "history" and c.evidence == clause.text[:240] for c in self.out):
                if not any(text.startswith(normalize(p)) for ps in terms.CONDITIONS.values() for p in ps):
                    label = text.upper() if len(text) <= 4 else text
                    self.add(clause, "history", f"History of {label}", context="past")

    def vitals(self, clause: Clause):
        low = clause.low
        temporal = self.temporal(clause)

        def vital(field: str, value: float, display: str, note: str | None = None):
            candidate = self.add(clause, "vitals." + field, value, display, temporal=temporal)
            if note:
                candidate.notes.append(note)
            if not plausible(field, value):
                candidate.needs_review = True
                candidate.notes.append(f"Outside the plausible range {PLAUSIBLE[field][0]}–{PLAUSIBLE[field][1]}. Recheck.")
            if temporal != "current":
                candidate.notes.append("Historical or reported reading. Not a current measurement.")

        bp = re.search(r"(?:\bbp\b|\bb\.p\.?|blood pressure|बीपी|బీపీ)" + LINK +
                       r"(\d{2,3})\s*(?:/|over|by|upon)\s*(\d{2,3})", low)
        if bp:
            vital("systolic", float(bp.group(1)), f"{bp.group(1)} mmHg")
            vital("diastolic", float(bp.group(2)), f"{bp.group(2)} mmHg")
        pulse = re.search(r"(?:\bpulse(?: rate)?|\bpr\b|heart rate|\bhr\b|नाड़ी|नब्ज़|पल्स|నాడి|పల్స్)" + LINK +
                          r"(\d{2,3})", low)
        if pulse:
            vital("heart_rate", float(pulse.group(1)), f"{pulse.group(1)} beats/min")
        rr = re.search(r"(?:\brr\b|resp(?:iratory)? rate|respiration(?: rate)?|breathing rate)" + LINK +
                       r"(\d{1,2})\b", low)
        if rr:
            vital("respiratory_rate", float(rr.group(1)), f"{rr.group(1)} breaths/min")
        temp = re.search(r"(?:\btemp(?:erature)?\b|\bt\s*[:=])" + LINK + r"(\d{2,3}(?:\.\d{1,2})?)\s*"
                         r"(°\s*[cf]\b|[cf]\b|degrees?\s*(?:celsius|fahrenheit|c|f)?)?", low)
        if temp:
            celsius, note = temperature_celsius(float(temp.group(1)), temp.group(2))
            vital("temperature", celsius, f"{celsius:g} °C", note)
        home = re.search(r"fever (?:of|was|upto|up to)\s*(\d{2,3}(?:\.\d)?)", low)
        if home and not temp:
            celsius, note = temperature_celsius(float(home.group(1)), None)
            candidate = self.add(clause, "vitals.temperature", celsius, f"{celsius:g} °C", temporal="reported")
            candidate.notes += [n for n in (note, "Patient-reported reading. Not a current measurement.") if n]
        spo2 = re.search(r"(?:spo2|sp02|spo 2|o2 sat(?:uration)?|oxygen saturation|oxygen level|saturation|\bsats?\b)" + LINK +
                         r"(\d{2,3})\s*%?", low)
        if spo2:
            vital("spo2", float(spo2.group(1)), f"{spo2.group(1)}%")

    def symptoms_from(self, clause: Clause):
        found = lexicon_extract(clause.text).symptoms
        context = context_of(clause.tokens, len(clause.tokens), len(clause.tokens))
        if contains(clause.tokens, FAMILY_INDEX):
            context = "family"
        elif contains(clause.tokens, PAST_INDEX) and not CURRENT_CUES.search(clause.low):
            context = "past"
        for symptom in found:
            state = symptom.state
            if state == "present" and context in ("family", "past"):
                state = context
            self.symptoms.append({"key": symptom.key, "label": symptom.as_dict()["label"], "state": state,
                                  "source": self.item.source, "evidence": clause.text[:240], "approximate": False})
        if self.item.source not in ("voice", "ocr"):
            return
        exact = {symptom.key for symptom in found}
        for key, phrases in SYMPTOM_PHRASES.items():  # approximate match for recognition variants
            if key in exact:
                continue
            for phrase in phrases:
                size = len(phrase.split())
                for i in range(len(clause.tokens) - size + 1):
                    window = " ".join(clause.tokens[i:i + size])
                    if not window.isascii() and window != phrase and ratio(window, phrase) >= 0.85:
                        self.symptoms.append({"key": key, "label": SYMPTOM_LABELS[key], "state": "uncertain",
                                              "source": self.item.source, "evidence": clause.text[:240],
                                              "approximate": True})
                        break
                else:
                    continue
                break

    def complaint(self):
        if self.item.source not in ("voice", "manual"):
            return
        text = self.item.text.strip()
        cue = re.search(r"(?:complain(?:ing|s)? of|c/o|presenting with|presents with|suffering from|brought with)\s+",
                        text, re.I)
        value = text[cue.end():].strip() if cue else text
        if value:
            candidate = Candidate("complaint", value[:2000], value[:2000], self.item.source, text[:240],
                                  min((c for _, _, c in self.item.spans), default=None) if not self.item.edited else None)
            self.out.append(candidate)

    def run(self):
        for clause in clauses(self.item.text):
            self.demographics(clause)
            self.conditions(clause)
            self.medications(clause)
            self.allergies(clause)
            self.history(clause)
            self.duration_and_severity(clause)
            self.vitals(clause)
            self.symptoms_from(clause)
        self.complaint()
        return self


def extract(items: list[SourceText], today: date | None = None) -> dict:
    today = today or date.today()
    candidates, statements, symptoms = [], [], []
    for item in items:
        if not item.text.strip():
            continue
        result = Extractor(item, today).run()
        candidates += result.out
        statements += result.statements
        symptoms += result.symptoms
    return {"candidates": candidates, "statements": statements, "symptoms": symptoms}
