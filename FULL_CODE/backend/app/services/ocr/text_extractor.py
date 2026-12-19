"""Tesseract OCR with per-word confidence, grouped into lines.

Words below ``UNCERTAIN`` confidence are marked uncertain; lines whose average confidence is
very low are marked unreadable. Nothing is auto-corrected here.
"""
import os
import shutil
from pathlib import Path

UNCERTAIN = 60
UNREADABLE = 40


def executable() -> str | None:
    configured = os.getenv("OPD_TESSERACT_CMD")
    if configured:
        return shutil.which(configured.strip('"'))
    found = shutil.which("tesseract")
    if found:
        return found
    for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if root := os.getenv(key):
            for base in (Path(root), Path(root) / "Programs"):
                path = base / "Tesseract-OCR" / "tesseract.exe"
                if path.is_file():
                    return str(path)
    return None


def locate() -> tuple[str | None, str | None]:
    """Return (tesseract executable, tessdata dir or None for the default)."""
    command = executable()
    tessdata = os.getenv("OPD_TESSDATA")
    if not tessdata:
        from backend.app.core.config import WORK
        local = WORK / "tessdata"
        tessdata = str(local) if (local / "eng.traineddata").exists() else None
    return command, tessdata


def configure():
    import pytesseract
    command, tessdata = locate()
    if command:
        pytesseract.pytesseract.tesseract_cmd = command
    if tessdata:
        os.environ["TESSDATA_PREFIX"] = tessdata  # inherited by the tesseract subprocess
    return pytesseract, None


def languages() -> list[str]:
    try:
        pytesseract, tessdata = configure()
        return sorted(pytesseract.get_languages(config=_config(tessdata)))
    except Exception:
        return []


def _config(_tessdata: str | None, extra: str = "") -> str:
    return extra


def osd_function():
    pytesseract, tessdata = configure()

    def osd(image):
        return pytesseract.image_to_osd(image, config=_config(tessdata, "--psm 0"), output_type=pytesseract.Output.DICT)
    return osd


def read(image, lang: str = "eng") -> dict:
    pytesseract, tessdata = configure()
    data = pytesseract.image_to_data(image, lang=lang, config=_config(tessdata, "--oem 1 --psm 3"),
                                     output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list] = {}
    for i, word in enumerate(data["text"]):
        word = (word or "").strip()
        confidence = float(data["conf"][i])
        if not word or confidence < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append((word, confidence))
    result, confidences = [], []
    for words in lines.values():
        mean = sum(c for _, c in words) / len(words)
        confidences += [c for _, c in words]
        result.append({
            "text": " ".join(w for w, _ in words),
            "confidence": round(mean / 100, 3),
            "uncertain_words": [w for w, c in words if c < UNCERTAIN],
            "unreadable": mean < UNREADABLE,
        })
    mean_confidence = round(sum(confidences) / len(confidences) / 100, 3) if confidences else None
    return {"lines": result, "mean_confidence": mean_confidence, "words": len(confidences),
            "uncertain_fraction": round(sum(c < UNCERTAIN for c in confidences) / len(confidences), 3) if confidences else None}
