import re
import unicodedata
from dataclasses import dataclass
from logging import getLogger
from pathlib import Path
from threading import Lock

logger = getLogger(__name__)

LEXICON = {
    "chest_pain": ("chest pain", "chest hurts", "chest lo noppi", "chaati noppi", "crushing chest pain", "ఛాతీలో నొప్పి", "ఛాతీలో నొప్పిగా", "గుండె నొప్పి", "सीने में दर्द", "छाती में दर्द", "seene mein dard"),
    "concerning_chest_pain": ("crushing chest pain", "severe chest pain", "severe chest pressure"),
    "breathing_difficulty": ("difficulty breathing", "hard to breathe", "shortness of breath", "breathlessness", "cannot breathe", "cant breathe", "can't breathe", "breathing problem", "ఊపిరి ఆడటం లేదు", "శ్వాస తీసుకోవడంలో ఇబ్బంది", "స్వాస తీసుకోవడంలో ఇబ్బంది", "oopiri aadatam ledu", "सांस लेने में दिक्कत", "साँस लेने में तकलीफ", "saans lene mein dikkat"),
    "severe_breathing": ("cannot breathe", "cant breathe", "can't breathe", "gasping for air", "ఊపిరి ఆడటం లేదు", "oopiri aadatam ledu", "सांस नहीं आ रही", "साँस नहीं आ रही", "saans nahi aa rahi"),
    "severe_bleeding": ("severe bleeding", "bleeding heavily", "bleeding won't stop", "bleeding wont stop", "తీవ్ర రక్తస్రావం", "बहुत खून बह रहा", "bahut khoon beh raha"),
    "loss_of_consciousness": ("unconscious", "loss of consciousness", "passed out", "not responding", "స్పృహ లేదు", "बेहोश", "behosh"),
    "fever": ("fever", "fevr", "high temperature", "జ్వరం", "jwaram", "बुखार", "bukhar"),
    "cough": ("cough", "coughing", "దగ్గు", "daggu", "खांसी", "खाँसी", "khansi"),
    "sore_throat": ("sore throat", "throat pain", "గొంతు నొప్పి", "gonthu noppi", "गले में दर्द", "gale mein dard"),
    "runny_nose": ("runny nose", "stuffy nose", "nasal congestion", "ముక్కు కారుతోంది", "नाक बह रही", "naak beh rahi"),
    "abdominal_pain": ("abdominal pain", "stomach pain", "belly hurts", "కడుపు నొప్పి", "kadupu noppi", "पेट में दर्द", "pet mein dard"),
    "vomiting": ("vomiting", "throwing up", "వాంతులు", "vaantulu", "उल्टी", "ulti"),
    "rash": ("rash", "skin rash", "skin itching", "itchy rash", "దద్దుర్లు", "దురద", "त्वचा पर दाने", "खुजली", "khujli"),
    "joint_pain": ("joint pain", "knee pain", "ankle pain", "మోకాలి నొప్పి", "keella noppi", "घुटने में दर्द", "जोड़ों में दर्द", "ghutne mein dard"),
    "headache": ("headache", "head ache", "తలనొప్పి", "talanoppi", "सिरदर्द", "सिर में दर्द", "sar dard"),
    "dizziness": ("dizziness", "dizzy", "తల తిరుగుతోంది", "चक्कर", "chakkar"),
}

LABELS = {key: key.replace("_", " ").capitalize() for key in LEXICON}
LABELS["severe_breathing"] = "Severe breathing difficulty"
NEGATION = (
    "no", "not", "don't", "denies", "without", "negative for", "never had",
    "లేదు", "లేవు", "కాదు", "ledu", "levu", "kaadu", "नहीं", "नही", "न", "nahi", "nahin",
)
UNCERTAINTY = (
    "maybe", "possibly", "not sure", "unsure", "unclear", "might be", "possible",
    "family history", "previously", "గతంలో", "ఏమో", "emo", "शायद", "पता नहीं", "shayad",
)
CLAUSES = re.compile(r"[,.!?;:\n।]+|\b(?:but|however|although|and i|and suddenly|and now|kaani)\b|(?:लेकिन|కానీ)")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return " ".join("".join(
        character if unicodedata.category(character)[0] in "LMN" else
        "" if character in {"'", "\u200c", "\u200d"} else " "
        for character in text
    ).split())


PHRASES = {key: tuple(set(map(normalize, phrases))) for key, phrases in LEXICON.items()}
NEGATED = tuple(map(normalize, NEGATION))
UNCERTAIN = tuple(map(normalize, UNCERTAINTY))


def has_phrase(text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {text} "


def detect_language(text: str, selected: str) -> str:
    scripts = set()
    for character in text:
        if unicodedata.category(character)[0] != "L":
            continue
        name = unicodedata.name(character, "")
        script = next((code for label, code in (("TELUGU", "te"), ("DEVANAGARI", "hi"), ("LATIN", "en")) if label in name), "other")
        scripts.add(script)
    if selected == "other" or "other" in scripts:
        return "other"
    if "te" in scripts and "hi" in scripts:
        return "mixed"
    if "te" in scripts or "hi" in scripts:
        return "te" if "te" in scripts else "hi"
    if selected != "auto":
        return selected
    normalized = normalize(text)
    if any(has_phrase(normalized, term) for term in ("naaku", "noppi", "ledu", "undi", "jwaram", "daggu", "vaantulu")):
        return "te"
    if any(has_phrase(normalized, term) for term in ("seene", "dard", "bukhar", "khansi", "ulti", "khujli", "chakkar", "saans")):
        return "hi"
    return "en"


@dataclass(frozen=True, slots=True)
class Symptom:
    key: str
    state: str

    def as_dict(self) -> dict:
        return {"key": self.key, "label": LABELS[self.key], "state": self.state}


@dataclass(slots=True)
class Extraction:
    language: str
    symptoms: list[Symptom]
    mode: str = "demo_lexicon"
    failed: bool = False

    @property
    def positive(self) -> set[str]:
        return {symptom.key for symptom in self.symptoms if symptom.state == "present"}


def lexicon_extract(text: str, selected: str = "auto") -> Extraction:
    matches: dict[str, set[str]] = {}
    for clause in CLAUSES.split(text.casefold()):
        padded = f" {normalize(clause)} "
        for key, phrases in PHRASES.items():
            for phrase in phrases:
                for match in re.finditer(rf"(?<= ){re.escape(phrase)}(?= )", padded):
                    before = " ".join(padded[:match.start()].split()[-5:])
                    after = " ".join(padded[match.end():].split()[:3])
                    if any(has_phrase(before, term) or has_phrase(after, term) for term in UNCERTAIN):
                        state = "uncertain"
                    elif any(has_phrase(before, term) for term in NEGATED) or any(
                        after == term or after.startswith(f"{term} ") or after.startswith(f"is {term}")
                        for term in ("absent", "denied", "नहीं", "नही", "లేదు", "ledu", "nahi")
                    ):
                        state = "negated"
                    else:
                        state = "present"
                    matches.setdefault(key, set()).add(state)
    symptoms = [Symptom(key, states.pop() if len(states) == 1 else "uncertain") for key, states in matches.items()]
    return Extraction(detect_language(text, selected), symptoms)


class ComplaintProcessor:
    def __init__(self, model_path: Path | None):
        self.model_path = model_path
        self.encoder = None
        self.references = None
        self.lock = Lock()
        self.load_failed = False

    def _encode(self, text: list[str]):
        import torch
        import torch.nn.functional as functional

        tokenizer, model = self.encoder
        tokens = tokenizer(text, return_tensors="pt", truncation=True, padding=True, max_length=128)
        with torch.inference_mode():
            hidden = model(**tokens).last_hidden_state
            mask = tokens["attention_mask"].unsqueeze(-1)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
            return functional.normalize(pooled)

    def _load(self):
        with self.lock:
            if self.load_failed:
                raise RuntimeError("Local NLP weights could not be loaded.")
            if self.references is not None:
                return
            try:
                import torch
                from transformers import AutoModel, AutoTokenizer

                torch.set_num_threads(min(torch.get_num_threads(), 2))
                model = AutoModel.from_pretrained(str(self.model_path), local_files_only=True, use_safetensors=True)
                model.eval()
                tokenizer = AutoTokenizer.from_pretrained(str(self.model_path), local_files_only=True)
                self.encoder = (tokenizer, model)
                self.references = self._encode([f"passage: {phrases[0]}" for phrases in LEXICON.values()])
            except Exception:
                self.load_failed = True
                logger.warning("The configured local multilingual encoder could not be loaded.")
                raise

    def warmup(self):
        try:
            self._load()
        except Exception:
            # A configured encoder failure is surfaced on each assessment through Extraction.failed.
            pass

    def extract(self, text: str, selected: str) -> Extraction:
        result = lexicon_extract(text, selected)
        if not self.model_path or result.language == "other":
            return result
        try:
            self._load()
            result.mode = "local_transformers"
            if not result.symptoms and text.strip():
                vector = self._encode([f"query: {text}"])
                similarities, indices = (vector @ self.references.T).topk(2, dim=1)
                best, next_best = similarities[0].tolist()
                if best >= 0.82 and best - next_best >= 0.025:
                    result.symptoms.append(Symptom(tuple(LEXICON)[indices[0, 0].item()], "uncertain"))
        except Exception:
            result.mode = "fallback_after_nlp_failure"
            result.failed = True
        return result
