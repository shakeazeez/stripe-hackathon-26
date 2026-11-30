"""Stable API error responses."""

from dataclasses import dataclass
from uuid import UUID


@dataclass
class ApiError(Exception):
    """Expected boundary error translated by the FastAPI adapter."""

    status_code: int
    code: str
    message: str
    detail: dict[str, object] | None = None


def error_payload(error: ApiError, request_id: UUID) -> dict[str, object]:
    """Render an expected error without sensitive context."""
    payload: dict[str, object] = {
        "code": error.code,
        "message": error.message,
        "request_id": str(request_id),
    }
    if error.detail is not None:
        payload["detail"] = error.detail
    return payload
