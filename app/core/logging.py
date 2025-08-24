"""Structured logging configuration."""

import logging
import uuid
from contextlib import contextmanager
from contextvars import ContextVar

import structlog

# Context variable for request ID
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def configure_logging(log_level: str = "INFO") -> None:
    """Configure structured logging."""

    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, log_level.upper()),
    )


def get_logger(name: str = None) -> structlog.BoundLogger:
    """Get a structured logger with request context."""
    logger = structlog.get_logger(name)

    # Add request ID to context if available
    request_id = request_id_ctx.get()
    if request_id:
        logger = logger.bind(request_id=request_id)

    return logger


@contextmanager
def log_context(request_id: str = None, **kwargs):
    """Context manager for adding structured logging context."""
    if not request_id:
        request_id = str(uuid.uuid4())

    token = request_id_ctx.set(request_id)
    try:
        yield request_id
    finally:
        request_id_ctx.reset(token)


def generate_request_id() -> str:
    """Generate a new request ID."""
    return str(uuid.uuid4())
