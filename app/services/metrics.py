

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import OutboxStatus
from app.repositories.orders import OrderRepository
from app.repositories.outbox import OutboxRepository
from app.schemas.common import Metrics

logger = get_logger(__name__)


class MetricsService:
    """Service for collecting and exposing metrics."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.order_repo = OrderRepository(session)
        self.outbox_repo = OutboxRepository(session)

    async def get_metrics(self) -> Metrics:
        """Get application metrics."""
        logger.info("Collecting metrics")

        # Count total orders
        total_orders = await self.order_repo.count()

        # Count pending outbox events
        outbox_pending = await self.outbox_repo.count_by_status(OutboxStatus.PENDING)

        # Count dead outbox events (as errors)
        worker_errors = await self.outbox_repo.count_by_status(OutboxStatus.DEAD)

        metrics = Metrics(
            total_orders=total_orders,
            outbox_pending=outbox_pending,
            worker_errors=worker_errors
        )

        logger.info("Metrics collected", metrics=metrics.model_dump())
        return metrics

    async def get_prometheus_metrics(self) -> str:
        """Get metrics in Prometheus format."""
        metrics = await self.get_metrics()

        prometheus_text = f"""# HELP orders_total Total number of orders
# TYPE orders_total counter
orders_total {metrics.total_orders}

# HELP outbox_pending_total Pending outbox events
# TYPE outbox_pending_total gauge
outbox_pending_total {metrics.outbox_pending}

# HELP worker_errors_total Worker errors (dead outbox events)
# TYPE worker_errors_total counter
worker_errors_total {metrics.worker_errors}
"""

        return prometheus_text
