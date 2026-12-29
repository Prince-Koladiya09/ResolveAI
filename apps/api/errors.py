from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, TimeoutError
from starlette.exceptions import HTTPException

from resolveai.telemetry import event


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def install_errors(app):
    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = uuid4().hex
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception:  # noqa: BLE001 - prevent raw exception details reaching access logs
            response = await error(
                request, Problem(500, "internal_error", "Request failed.")
            )
        route = getattr(request.scope.get("route"), "path", "unknown")
        event(
            (
                request.method
                if request.method in {"GET", "POST", "PUT", "DELETE", "PATCH"}
                else "OTHER"
            )
            + " "
            + route,
            started,
            request_id=request.state.request_id,
            status=response.status_code,
            error=getattr(request.state, "error_code", None),
        )
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Problem)
    async def error(request, exc):
        request.state.error_code = exc.code
        return JSONResponse(
            {
                "code": exc.code,
                "message": exc.message,
                "request_id": request.state.request_id,
            },
            status_code=exc.status,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return await error(
            request, Problem(422, "invalid_fields", "Check the submitted fields.")
        )

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return await error(
            request,
            Problem(exc.status_code, "http_error", "Request could not be processed."),
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(TimeoutError)
    async def outage(request, exc):
        return await error(
            request, Problem(503, "unavailable", "Service temporarily unavailable.")
        )
