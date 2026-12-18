"""Prepare the optional AI-assisted intake: OCR language data and the speech model.

Run after ``pip install -r requirements/intake.txt`` (setup_intake.bat does both).
Everything is stored locally; nothing is uploaded. Safe to run repeatedly.
"""
import shutil
import sys
import urllib.request
from pathlib import Path

from backend.app.core.config import WORK
from backend.app.services.ocr.text_extractor import locate

TESSDATA = WORK / "tessdata"
# Fast LSTM models from the official tesseract-ocr/tessdata_fast repository (Apache-2.0).
SOURCE = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{}.traineddata"
LANGUAGES = ("eng", "osd", "hin", "tel")


def tessdata() -> bool:
    command, _ = locate()
    if not command:
        print("Tesseract OCR is not installed. Install it with:\n"
              "    winget install -e --id UB-Mannheim.TesseractOCR\n"
              "then run setup_intake.bat again. Document scanning stays disabled until then.")
        return False
    TESSDATA.mkdir(parents=True, exist_ok=True)
    bundled = Path(command).parent / "tessdata"
    for language in LANGUAGES:
        target = TESSDATA / f"{language}.traineddata"
        if target.exists() and target.stat().st_size > 0:
            continue
        local = bundled / target.name
        if local.exists():
            shutil.copyfile(local, target)
            print(f"Copied {target.name} from the Tesseract installation.")
            continue
        print(f"Downloading {target.name} …")
        partial = target.with_suffix(".part")
        with urllib.request.urlopen(SOURCE.format(language), timeout=120) as response, partial.open("wb") as file:
            shutil.copyfileobj(response, file)
        partial.replace(target)
    print(f"OCR language data ready in {TESSDATA}")
    return True


def speech_model() -> bool:
    try:
        from backend.app.services.speech.transcriber import Transcriber
    except ImportError as error:
        print(f"Speech recognition packages are missing ({error}). Run: pip install -r requirements/intake.txt")
        return False
    transcriber = Transcriber()
    print(f"Loading speech model {transcriber.model_name} (downloads ~1.6 GB on first run) …")
    transcriber.warmup()  # never raises; failures are reported through status()
    status = transcriber.status()
    if not status["loaded"]:
        print(f"Speech model could not be loaded: {status['reason']}")
        return False
    print(f"Speech model ready on {status['device']} ({status['compute_type']}).")
    return True


def main() -> int:
    ocr = tessdata()
    voice = speech_model()
    print(f"\nDocument scanning: {'ready' if ocr else 'NOT available'}  ·  Voice intake: {'ready' if voice else 'NOT available'}")
    print("Manual entry and emergency assistance work either way.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
