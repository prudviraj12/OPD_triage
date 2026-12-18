"""Reject state-changing requests from unknown origins and stop browsers caching API responses."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from ..core.config import Settings


def add_request_protection(app: FastAPI, settings: Settings) -> None:
    @app.middleware("http")
    async def protect_patient_responses(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in {"POST", "PATCH"} and origin and origin not in settings.origins:
            return JSONResponse({"message": "Origin is not allowed."}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response
