import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.config import Settings
from backend.app.core.exceptions import register_exception_handlers
from backend.app.database import make_engine, make_session_factory
from backend.app.middleware.request_protection import add_request_protection
from backend.app.api.routes import (
    auth,
    devices,
    emergency,
    ocr,
    patient,
    returning,
    smart_intake,
    visits,
    voice,
    workspace,
)
from backend.app.services.assessments.safety_rules import SafetyRules
from backend.app.services.assessments.assessment import ModelStore
from backend.app.services.assessments.catalog import level_labels
from backend.app.services.assessments.language import ComplaintProcessor
from .services.ocr.document_reader import DocumentReader
from .services.speech.transcriber import Transcriber


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        warmups = [asyncio.create_task(asyncio.to_thread(application.state.models.get))]
        if settings.ai_warmup:
            warmups.append(asyncio.create_task(asyncio.to_thread(application.state.transcriber.warmup)))
        try:
            yield
        finally:
            for warmup in warmups:
                warmup.cancel()
            with suppress(asyncio.CancelledError):
                await asyncio.gather(*warmups)
            engine.dispose()

    app = FastAPI(title="OPD Triage Assistant", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.rules = SafetyRules.load(settings.rules_path)
    app.state.levels = level_labels()
    app.state.models = ModelStore(settings.model_dir)
    app.state.complaints = ComplaintProcessor(settings.nlp_path)
    app.state.transcriber = Transcriber()
    app.state.documents = DocumentReader()
    app.add_middleware(
        CORSMiddleware, allow_origins=list(settings.origins), allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"], allow_headers=["Content-Type"],
    )

    add_request_protection(app, settings)
    register_exception_handlers(app)

    @app.get("/api/health", tags=["Health"])
    def health():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT version_num FROM alembic_version"))
            return {"status": "ready", "database": engine.dialect.name}
        except SQLAlchemyError:
            return JSONResponse({"status": "database_unavailable", "message": "Check the connection and database migrations."}, status_code=503)

    for router in (
        auth.router, patient.router, visits.router, workspace.router, emergency.router, emergency.patient_router,
        returning.router, smart_intake.router, voice.router, voice.patient_router, ocr.router, devices.router,
    ):
        app.include_router(router)
    return app


app = create_app()
