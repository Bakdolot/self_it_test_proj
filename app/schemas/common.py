"""Common schemas."""

from typing import Any

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Error response schema."""

    error: str
    details: dict[str, Any] | None = None


class SuccessResponse(BaseModel):
    """Success response schema."""

    message: str
    data: dict[str, Any] | None = None


class HealthCheck(BaseModel):
    """Health check response schema."""

    status: str
    timestamp: str
    version: str = "1.0.0"


class Metrics(BaseModel):
    """Metrics response schema."""

    total_orders: int
    outbox_pending: int
    worker_errors: int
