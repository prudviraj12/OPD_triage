import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from .config import Settings
from .database import make_engine, make_session_factory
from .routes import auth, devices, emergency, ocr, patient, returning, smart_intake, visits, voice, workspace
from .safety.engine import SafetyRules
from .services.assessment import ModelStore
from .services.catalog import level_labels
from .services.language import ComplaintProcessor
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

    @app.middleware("http")
    async def protect_patient_responses(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in {"POST", "PATCH"} and origin and origin not in settings.origins:
            return JSONResponse({"message": "Origin is not allowed."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException):
        return JSONResponse({"message": str(error.detail)}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError):
        issues = [
            {"field": ".".join(map(str, issue["loc"][1:])), "message": issue["msg"].removeprefix("Value error, ")}
            for issue in error.errors()
        ]
        return JSONResponse({"message": "Check the highlighted information.", "issues": issues}, status_code=422)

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
