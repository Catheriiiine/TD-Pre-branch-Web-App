from app.schemas.common import ApiError, ErrorDetail
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

# Documents the shared error shape in /docs and in the generated TypeScript types,
# so the frontend sees {"error": {...}} instead of FastAPI's default 422 body.
ERROR_RESPONSES: dict[int | str, dict] = {
    404: {"model": ApiError, "description": "Session or booking not found"},
    409: {"model": ApiError, "description": "Request ID reused or time taken"},
    422: {"model": ApiError, "description": "Invalid request"},
    503: {"model": ApiError, "description": "Assistant unavailable"},
}


class DomainError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def installErrorHandlers(app: FastAPI) -> None:
    """Register handlers that turn every error into the team's ApiError shape."""

    @app.exception_handler(DomainError)
    async def handleDomainError(_request: Request, exc: DomainError) -> JSONResponse:
        """Return a project error with its own status, code and message."""
        return JSONResponse(
            status_code=exc.status,
            content=ApiError(
                error=ErrorDetail(code=exc.code, message=exc.message)
            ).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def handleInvalidRequest(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return a 422 that lists each invalid field."""
        fields = {
            ".".join(str(part) for part in error["loc"][1:]): error["msg"]
            for error in exc.errors()
        }
        return JSONResponse(
            status_code=422,
            content=ApiError(
                error=ErrorDetail(
                    code="validation_error",
                    message="Check the highlighted fields and try again.",
                    field_errors=fields,
                )
            ).model_dump(),
        )

    @app.exception_handler(HTTPException)
    async def handleHttpError(_request: Request, exc: HTTPException) -> JSONResponse:
        """Return any other HTTP error, such as an unknown URL, in the ApiError shape."""
        return JSONResponse(
            status_code=exc.status_code,
            content=ApiError(
                error=ErrorDetail(code="http_error", message=str(exc.detail))
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def handleUnexpectedError(_request: Request, _exc: Exception) -> JSONResponse:
        """Return a friendly 500 instead of a Python stack trace."""
        return JSONResponse(
            status_code=500,
            content=ApiError(
                error=ErrorDetail(
                    code="internal_error",
                    message="The demo could not complete this request. Please try again.",
                )
            ).model_dump(),
        )
