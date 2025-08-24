import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import (
    BaseServiceException,
    IdempotencyKeyConflictError,
    InsufficientStockError,
    InvalidOrderStatusError,
    InvalidWebhookSignatureError,
    OrderNotFoundError,
    PaymentError,
    ProductNotFoundError,
    RateLimitExceededError,
)
from app.core.logging import (
    configure_logging,
    generate_request_id,
    get_logger,
    log_context,
)
from app.routers import admin, health, orders, payments, products
from app.services.rate_limiting import rate_limit_service
from app.workers.outbox_worker import OutboxWorker

configure_logging(settings.log_level)
logger = get_logger(__name__)


outbox_worker = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global outbox_worker

    logger.info(
        "Starting Orders Service", version="1.0.0", environment=settings.environment
    )

    outbox_worker = OutboxWorker()
    worker_task = asyncio.create_task(outbox_worker.start())

    logger.info("Application started successfully")

    try:
        yield
    finally:
        logger.info("Shutting down application")

        if outbox_worker:
            await outbox_worker.stop()

        await rate_limit_service.close()

        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass

        logger.info("Application shutdown complete")


app = FastAPI(
    title="Orders Service v2",
    description="Orders service with reservation and payments (Saga pattern)",
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Add request logging and correlation ID."""
    request_id = generate_request_id()

    with log_context(request_id=request_id):
        logger.info(
            "Request started",
            method=request.method,
            url=str(request.url),
            headers=dict(request.headers),
        )

        start_time = asyncio.get_event_loop().time()
        response = await call_next(request)
        process_time = asyncio.get_event_loop().time() - start_time

        logger.info(
            "Request completed",
            method=request.method,
            url=str(request.url),
            status_code=response.status_code,
            process_time=round(process_time, 4),
        )

        response.headers["X-Request-ID"] = request_id
        return response


@app.exception_handler(BaseServiceException)
async def service_exception_handler(
    request: Request, exc: BaseServiceException
) -> JSONResponse:
    """Handle service exceptions."""
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR

    if isinstance(exc, ProductNotFoundError | OrderNotFoundError):
        status_code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, InsufficientStockError | InvalidOrderStatusError):
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(exc, IdempotencyKeyConflictError):
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(exc, RateLimitExceededError):
        status_code = status.HTTP_429_TOO_MANY_REQUESTS
    elif isinstance(exc, InvalidWebhookSignatureError):
        status_code = status.HTTP_400_BAD_REQUEST
    elif isinstance(exc, PaymentError):
        status_code = status.HTTP_400_BAD_REQUEST

    logger.error(
        "Service exception",
        exception_type=type(exc).__name__,
        message=exc.message,
        details=exc.details,
    )

    return JSONResponse(
        status_code=status_code, content={"error": exc.message, "details": exc.details}
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    logger.error(
        "Unexpected exception",
        exception_type=type(exc).__name__,
        message=str(exc),
        url=str(request.url),
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "details": {"type": type(exc).__name__},
        },
    )


app.include_router(health.router)
app.include_router(admin.router)
app.include_router(products.router)
app.include_router(orders.router)
app.include_router(payments.router)


@app.get("/")
async def root() -> dict[str, Any]:
    """Root endpoint."""
    return {
        "service": "Orders Service v2",
        "version": "1.0.0",
        "description": "Orders service with reservation and payments (Saga pattern)",
        "endpoints": {
            "health": "/healthz",
            "metrics": "/metrics",
            "admin": "/admin",
            "products": "/products",
            "orders": "/orders",
            "payments": "/payments",
        },
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level=settings.log_level.lower(),
    )
# Test comment
