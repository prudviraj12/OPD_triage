"""Smart intake: structured extraction, adaptive questions and AI capability status."""
from fastapi import APIRouter, Request

from backend.app.schemas.extraction import ExtractRequest, QuestionRequest
from backend.app.services.intake import assistant, question_engine
from backend.app.services.intake.entity_extractor import Candidate, SourceText
from backend.app.services.intake.validators import parse_date
from backend.app.api.dependencies import Nurse

router = APIRouter(prefix="/api/intake", tags=["Smart intake"])


@router.get("/capabilities")
def capabilities(request: Request, _: Nurse):
    """Which optional AI features are usable. Manual entry is always available."""
    state = request.app.state
    return {"voice": state.transcriber.status(), "ocr": state.documents.status(), "manual": {"available": True}}


@router.post("/extract")
def extract(data: ExtractRequest, request: Request, _: Nurse):
    sources = [SourceText(item.source, item.text, edited=item.edited,
                          document_date=parse_date(item.document_date) if item.document_date else None)
               for item in data.sources]
    structured = [Candidate(item.field, item.value, item.value, item.source, item.note or "Verified patient record",
                            temporal="historical", needs_review=True,
                            notes=["From a previous visit. Confirm it is still correct."] if item.source == "history" else [])
                  for item in data.structured]
    current = {key: value for key, value in data.current.items() if value not in (None, "")}
    return assistant.analyse(sources, current, set(data.verified), request.app.state.rules, structured)


@router.post("/questions")
def questions(data: QuestionRequest, request: Request, _: Nurse):
    values = data.values
    flat = {key: str(value) for key, value in values.items() if isinstance(value, (str, int, float)) and value != ""}
    for key, value in (values.get("vitals") or {}).items():
        if value not in (None, ""):
            flat["vitals." + key] = str(value)
    preview = assistant.emergency_preview(request.app.state.rules, flat, {})
    preview["includes_unverified"] = False
    return {"emergency": preview, **question_engine.next_questions(values, data.done, data.language)}
