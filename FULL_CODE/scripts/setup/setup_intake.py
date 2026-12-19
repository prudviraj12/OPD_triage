"""Prepare the optional AI-assisted intake: OCR language data and the speech model.

Run after ``pip install -r requirements/intake.txt`` (setup_intake.bat does both).
Everything is stored locally; nothing is uploaded. Safe to run repeatedly.
"""
import os
import shutil
import sys
import subprocess
import urllib.request
from pathlib import Path

from backend.app.core.config import WORK, Settings
from backend.app.services.ocr.text_extractor import locate

# Fast LSTM models from the official tesseract-ocr/tessdata_fast repository (Apache-2.0).
SOURCE = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{}.traineddata"
LANGUAGES = ("eng", "osd", "hin", "tel")


def tessdata() -> bool:
    target_dir = Path(os.getenv("OPD_TESSDATA") or WORK / "tessdata")
    command, _ = locate()
    if not command and not os.getenv("OPD_TESSERACT_CMD") and shutil.which("winget"):
        subprocess.run(["winget", "install", "-e", "--id", "UB-Mannheim.TesseractOCR",
                        "--accept-package-agreements", "--accept-source-agreements"], check=False)
        command, _ = locate()
    if not command:
        print("Tesseract OCR is not installed. Install it with:\n"
              "    winget install -e --id UB-Mannheim.TesseractOCR\n"
              "then run setup_intake.bat again. Document scanning stays disabled until then.")
        return False
    target_dir.mkdir(parents=True, exist_ok=True)
    bundled = Path(command).parent / "tessdata"
    for language in LANGUAGES:
        target = target_dir / f"{language}.traineddata"
        if target.exists() and target.stat().st_size > 0:
            continue
        local = bundled / target.name
        if local.exists():
            shutil.copyfile(local, target)
            print(f"Copied {target.name} from the Tesseract installation.")
            continue
        print(f"Downloading {target.name} ...")
        partial = target.with_suffix(".part")
        with urllib.request.urlopen(SOURCE.format(language), timeout=120) as response, partial.open("wb") as file:
            shutil.copyfileobj(response, file)
        partial.replace(target)
    print(f"OCR language data ready in {target_dir}")
    from backend.app.services.ocr.document_reader import DocumentReader
    status = DocumentReader().status()
    if not status["available"] or len(status["languages"]) != 3:
        print(status["reason"] or "Check eng, hin and tel traineddata files.")
        return False
    return True


def speech_model() -> bool:
    try:
        from backend.app.services.speech.transcriber import Transcriber
    except ImportError as error:
        print(f"Speech recognition packages are missing ({error}). Run: pip install -r requirements/intake.txt")
        return False
    transcriber = Transcriber()
    print(f"Loading speech model {transcriber.model_name} (downloads ~1.6 GB on first run) ...")
    transcriber.local_model(download=True)
    transcriber.warmup()
    status = transcriber.status()
    if not status["loaded"]:
        print(f"Speech model could not be loaded: {status['reason']}")
        return False
    print(f"Speech model ready on {status['device']} ({status['compute_type']}).")
    return True


def main() -> int:
    Settings.from_env()
    results = []
    for prepare in (tessdata, speech_model):
        try:
            results.append(prepare())
        except Exception as error:
            print(f"{prepare.__name__} failed ({error}). Check network, paths and dependencies.")
            results.append(False)
    ocr, voice = results
    print(f"\nDocument scanning: {'ready' if ocr else 'NOT available'}  |  Voice intake: {'ready' if voice else 'NOT available'}")
    print("Manual entry and emergency assistance work either way.")
    return 0 if ocr and voice else 1


if __name__ == "__main__":
    sys.exit(main())
