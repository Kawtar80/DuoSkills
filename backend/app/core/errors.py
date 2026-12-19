"""Business errors raised by CRUD/service code, independent of HTTP.

Services raise these; `register_error_handlers` turns them into HTTP
responses with the same `{"detail": "..."}` shape FastAPI uses everywhere.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFoundError(DomainError):
    """The resource does not exist OR the caller is not allowed to see it.

    Using 404 for both avoids revealing that another user's record exists.
    """

    status_code = 404


class ForbiddenError(DomainError):
    """The caller can see the resource but may not perform this action."""

    status_code = 403


class ConflictError(DomainError):
    """The request conflicts with the current state (duplicate, locked record...)."""

    status_code = 409


class BadRequestError(DomainError):
    status_code = 400


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain_error_handler(_request: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
