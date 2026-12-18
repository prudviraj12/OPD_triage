"""Speech-to-text for nurses (with structured extraction) and patients (transcript only)."""
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from backend.app.core.ai_runtime import read_upload, run_ai
from backend.app.services.emergency.quick_registration import RateLimiter
from backend.app.services.intake import assistant
from backend.app.services.intake.entity_extractor import SourceText
from backend.app.services.speech.audio_processor import MAX_BYTES, AudioError
from backend.app.services.speech.transcriber import SpeechUnavailable
from backend.app.services.patients.visits import audit
from backend.app.api.dependencies import Db, Nurse
from .patient import session_key

router = APIRouter(prefix="/api/voice", tags=["Voice intake"])
patient_router = APIRouter(prefix="/api/check-in/voice", tags=["Voice intake"])
PATIENT_LIMIT = RateLimiter(limit=12, seconds=3600)
Language = Literal["auto", "en", "hi", "te"]


async def transcribe(request: Request, audio: UploadFile, language: str, consent: bool) -> dict:
    if not consent:
        await audio.close()
        raise HTTPException(422, "Record consent before using voice input. Manual entry is always available.")
    data = await read_upload(request, audio, MAX_BYTES)
    try:
        return await run_ai(request.app.state.transcriber.transcribe, data, language)
    except AudioError as error:
        raise HTTPException(422, str(error)) from None
    except SpeechUnavailable as error:
        raise HTTPException(503, f"{error} Continue with manual entry.") from None
    finally:
        del data  # the recording is never stored


@router.post("/transcribe")
async def nurse_transcribe(request: Request, db: Db, nurse: Nurse, audio: UploadFile = File(...),
                           language: Language = Form("auto"), consent: bool = Form(False),
                           current: str = Form("{}"), verified: str = Form("[]")):
    result = await transcribe(request, audio, language, consent)
    analysis = None
    if result["text"]:
        form, locked = assistant.form_context(current, verified)
        analysis = assistant.analyse(
            [SourceText("voice", result["text"], spans=_spans(result["segments"]))], form, locked,
            request.app.state.rules)
    # Audit the event without any transcript content.
    audit(db, nurse.id, "voice_transcribed", None, seconds=result["duration_seconds"], language=result["language"],
          device=result.get("device"), latency_ms=result["latency_ms"])
    db.commit()
    return {**result, "analysis": analysis}


@patient_router.post("")
async def patient_transcribe(request: Request, audio: UploadFile = File(...), language: Language = Form("auto"),
                             consent: bool = Form(False)):
    session = session_key(request)
    if not session:
        await audio.close()
        raise HTTPException(401, "Enable cookies to use voice input, or type your answer.")
    if not PATIENT_LIMIT.allow(session):
        await audio.close()
        raise HTTPException(429, "Voice input limit reached. Please type your answer.")
    result = await transcribe(request, audio, language, consent)
    return {key: result.get(key) for key in ("text", "language", "no_speech", "duration_seconds", "latency_ms")} | {
        "warnings": result["quality"]["warnings"]}


def _spans(segments: list[dict]) -> list[tuple[int, int, float]]:
    spans, position = [], 0
    for segment in segments:
        end = position + len(segment["text"])
        spans.append((position, end, segment["confidence"]))
        position = end + 1  # joined with single spaces
    return spans
