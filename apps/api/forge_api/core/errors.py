"""Consistent error envelope: {"error": {"code", "message", "details", "request_id"}}."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from forge_api.core.logging import request_id_var


class DomainError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str, *, code: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        self.details = details or {}


class NotFound(DomainError):
    status_code, code = 404, "NOT_FOUND"


class Forbidden(DomainError):
    status_code, code = 403, "FORBIDDEN"


class Unauthorized(DomainError):
    status_code, code = 401, "UNAUTHORIZED"


class Conflict(DomainError):
    status_code, code = 409, "CONFLICT"


class InsufficientStock(Conflict):
    code = "INSUFFICIENT_STOCK"


class InvalidTransition(Conflict):
    code = "INVALID_STATE_TRANSITION"


class ValidationFailed(DomainError):
    status_code, code = 422, "VALIDATION_ERROR"


def _body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}, "request_id": request_id_var.get()}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errs = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content=_body("VALIDATION_ERROR", "Request validation failed", {"errors": errs}))

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_body(f"HTTP_{exc.status_code}", str(exc.detail)))
