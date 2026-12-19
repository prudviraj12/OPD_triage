"""Read prescriptions, reports, referrals and hospital records (JPG/PNG/PDF).

* Files are validated by signature (not by name), limited in size and page count, and
  processed entirely in memory. Nothing is written to disk or stored.
* PDFs with a digital text layer are read directly (no OCR errors); scanned pages are
  rendered at 200 dpi and OCR'd.
* Every value read from a document is historical and needs nurse review. Handwriting is
  never assumed to be read correctly.
"""
import time

from backend.app.core.ai_runtime import installed
from . import image_processor, text_extractor

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 5
RENDER_DPI = 200
KINDS = {b"\xff\xd8\xff": "jpeg", b"\x89PNG\r\n\x1a\n": "png", b"%PDF-": "pdf"}
LANGUAGES = {"eng": "English", "eng+hin": "English + Hindi", "eng+tel": "English + Telugu"}


class DocumentError(ValueError):
    pass


def kind_of(data: bytes) -> str:
    for signature, kind in KINDS.items():
        if data.startswith(signature):
            return kind
    raise DocumentError("Unsupported file. Upload a JPG, PNG or PDF document.")


class DocumentReader:
    def __init__(self):
        self._languages: list[str] | None = None

    def status(self) -> dict:
        missing = [name for name in ("cv2", "pytesseract", "pymupdf") if not installed(name)]
        command, tessdata = text_extractor.locate() if not missing else (None, None)
        if missing:
            reason = "Missing Python packages: " + ", ".join(missing)
        elif not command:
            reason = "Tesseract OCR is not installed."
        else:
            reason = None
        if reason is None and self._languages is None:
            self._languages = text_extractor.languages()
        available = reason is None and "eng" in (self._languages or [])
        return {"available": available, "reason": reason or (None if available else "English OCR data is missing."),
                "languages": [{"code": code, "label": label} for code, label in LANGUAGES.items()
                              if all(part in (self._languages or []) for part in code.split("+"))],
                "engine": "Tesseract", "max_mb": MAX_BYTES // (1024 * 1024), "max_pages": MAX_PAGES}

    def read(self, data: bytes, lang: str = "eng") -> dict:
        started = time.perf_counter()
        if lang not in LANGUAGES:
            raise DocumentError("Select a supported OCR language.")
        status = self.status()
        if not status["available"]:
            raise RuntimeError(status["reason"])
        if lang not in {item["code"] for item in status["languages"]}:
            raise DocumentError("OCR language data missing. Choose another language or run setup_intake.bat.")
        kind = kind_of(data)
        pages = self._pdf(data, lang) if kind == "pdf" else [self._image(image_processor.decode(data), lang, 1)]
        text = "\n".join(page["text"] for page in pages)
        ocr_pages = [page for page in pages if page["method"] == "ocr"]
        confidences = [page["quality"]["mean_confidence"] for page in ocr_pages if page["quality"]["mean_confidence"]]
        warnings = []
        if any(page["quality"]["blurred"] for page in ocr_pages):
            warnings.append("The image looks blurred. Retake the photo in good light, held steady.")
        if ocr_pages and (not confidences or min(confidences) < 0.6):
            warnings.append("Low recognition confidence. Treat every value as uncertain and check the original.")
        if len(text.strip()) < 20:
            warnings.append("No readable text was found. Enter the details manually.")
        if ocr_pages:
            warnings.append("Handwriting and stamps may be misread. Verify every value against the document.")
        return {"kind": kind, "pages": pages, "text": text, "warnings": warnings,
                "unreadable": len(text.strip()) < 20 or (bool(ocr_pages) and bool(confidences) and max(confidences) < 0.45),
                "latency_ms": round((time.perf_counter() - started) * 1000), "language": lang}

    def _pdf(self, data: bytes, lang: str) -> list[dict]:
        import pymupdf as fitz
        import numpy as np
        try:
            document = fitz.open(stream=data, filetype="pdf")
        except Exception:
            raise DocumentError("The PDF could not be opened.") from None
        with document:
            if document.needs_pass:
                raise DocumentError("Password-protected PDFs are not supported.")
            if document.page_count > MAX_PAGES:
                raise DocumentError(f"The PDF has {document.page_count} pages. The limit is {MAX_PAGES}.")
            pages = []
            for index, page in enumerate(document, start=1):
                layer = page.get_text("text").strip()
                if len(layer) >= 20:
                    pages.append({"index": index, "method": "text_layer", "text": layer,
                                  "lines": [{"text": line, "confidence": None, "uncertain_words": [], "unreadable": False}
                                            for line in layer.splitlines() if line.strip()],
                                  "quality": {"mean_confidence": None, "blurred": False}, "steps": ["digital text layer"]})
                    continue
                if page.rect.width * page.rect.height * (RENDER_DPI / 72) ** 2 > image_processor.MAX_PIXELS:
                    raise DocumentError("The PDF page is too large. Export a smaller page or use manual entry.")
                pixmap = page.get_pixmap(dpi=RENDER_DPI, colorspace=fitz.csGRAY)
                image = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width)
                pages.append(self._image(image, lang, index))
            return pages

    def _image(self, image, lang: str, index: int) -> dict:
        prepared = image_processor.prepare(image, text_extractor.osd_function())
        result = text_extractor.read(prepared.image, lang)
        if result["mean_confidence"] is not None and result["mean_confidence"] < 0.5:
            # Binarisation can hurt faint or photographed text; retry on the enhanced greyscale.
            retry = text_extractor.read(prepared.gray, lang)
            if (retry["mean_confidence"] or 0) > result["mean_confidence"]:
                result = retry
                prepared.steps.append("re-read on greyscale (better confidence)")
        return {"index": index, "method": "ocr", "text": "\n".join(line["text"] for line in result["lines"]),
                "lines": result["lines"], "steps": prepared.steps,
                "rotation": prepared.rotation, "deskew_angle": prepared.deskew_angle,
                "quality": {"mean_confidence": result["mean_confidence"], "words": result["words"],
                            "uncertain_fraction": result["uncertain_fraction"],
                            "blur_score": prepared.blur_score,
                            "blurred": prepared.blur_score < image_processor.BLUR_THRESHOLD}}
