

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.database import get_db
from app.schemas.common import HealthCheck, Metrics
from app.services.metrics import MetricsService

logger = get_logger(__name__)
router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthCheck)
async def health_check() -> HealthCheck:
    """Health check endpoint."""
    logger.info("Health check requested")

    return HealthCheck(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        version="1.0.0"
    )


@router.get("/metrics", response_model=Metrics)
async def get_metrics(
    session: Annotated[AsyncSession, Depends(get_db)]
) -> Metrics:
    """Get application metrics in JSON format."""
    logger.info("Metrics requested")

    service = MetricsService(session)
    metrics = await service.get_metrics()

    return metrics


@router.get("/metrics/prometheus")
async def get_prometheus_metrics(
    session: Annotated[AsyncSession, Depends(get_db)]
) -> Response:
    """Get metrics in Prometheus format."""
    logger.info("Prometheus metrics requested")

    service = MetricsService(session)
    prometheus_text = await service.get_prometheus_metrics()

    return Response(
        content=prometheus_text,
        media_type="text/plain"
    )
