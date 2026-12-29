from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, TimeoutError
from starlette.exceptions import HTTPException


class Problem(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


def install_errors(app):
    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Problem)
    async def error(request, exc):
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
