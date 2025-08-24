"""Custom exceptions for the application."""

from typing import Any


class BaseServiceException(Exception):
    """Base exception for service errors."""

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        self.message = message
        self.details = details or {}
        super().__init__(message)


class ProductNotFoundError(BaseServiceException):
    """Product not found exception."""

    pass


class InsufficientStockError(BaseServiceException):
    """Insufficient stock exception."""

    pass


class OrderNotFoundError(BaseServiceException):
    """Order not found exception."""

    pass


class InvalidOrderStatusError(BaseServiceException):
    """Invalid order status for operation."""

    pass


class IdempotencyKeyConflictError(BaseServiceException):
    """Idempotency key conflict exception."""

    pass


class RateLimitExceededError(BaseServiceException):
    """Rate limit exceeded exception."""

    pass


class PaymentError(BaseServiceException):
    """Payment processing error."""

    pass


class InvalidWebhookSignatureError(BaseServiceException):
    """Invalid webhook signature exception."""

    pass
