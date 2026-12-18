"""Uniform JSON error responses: ``{"message": ...}`` and, for validation errors, ``issues``."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


def register_exception_handlers(app: FastAPI) -> None:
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
