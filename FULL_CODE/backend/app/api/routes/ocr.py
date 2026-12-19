"""Document scanning (OCR) for nurses. Documents are processed in memory and never stored."""
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from backend.app.core.ai_runtime import read_upload, run_ai
from backend.app.services.intake import assistant
from backend.app.services.intake.entity_extractor import SourceText
from backend.app.services.ocr.document_reader import MAX_BYTES, DocumentError
from backend.app.services.ocr.image_processor import ImageError
from backend.app.services.patients.visits import audit
from backend.app.api.dependencies import Db, Nurse

router = APIRouter(prefix="/api/ocr", tags=["Document scanning"])


@router.post("/scan")
async def scan(request: Request, db: Db, nurse: Nurse, document: UploadFile = File(...),
               language: Literal["eng", "eng+hin", "eng+tel"] = Form("eng"), consent: bool = Form(False),
               current: str = Form("{}"), verified: str = Form("[]")):
    if not consent:
        await document.close()
        raise HTTPException(422, "Record consent before scanning a document. Manual entry is always available.")
    data = await read_upload(request, document, MAX_BYTES)
    try:
        result = await run_ai(request.app.state.documents.read, data, language)
    except (DocumentError, ImageError) as error:
        raise HTTPException(422, str(error)) from None
    except (RuntimeError, ImportError, OSError):
        raise HTTPException(503, "Document scanning failed. Check Tesseract and run setup_intake.bat. "
                                 "Continue with manual entry.") from None
    finally:
        del data
    spans, position = [], 0
    for page in result["pages"]:
        for line in page["lines"]:
            end = position + len(line["text"])
            if line["confidence"] is not None:
                spans.append((position, end, line["confidence"]))
            position = end + 1
    form, locked = assistant.form_context(current, verified)
    analysis = assistant.analyse([SourceText("ocr", result["text"], spans=spans)], form, locked, request.app.state.rules)
    audit(db, nurse.id, "document_scanned", None, kind=result["kind"], pages=len(result["pages"]),
          latency_ms=result["latency_ms"], unreadable=result["unreadable"])
    db.commit()
    return {**result, "analysis": analysis}
