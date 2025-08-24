"""Outbox pattern worker for processing events."""

import asyncio
from datetime import datetime, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.json_encoder import safe_json_loads
from app.core.logging import get_logger, log_context
from app.db.database import AsyncSessionLocal
from app.repositories.outbox import OutboxRepository
from app.schemas.payments import PaymentRequest

logger = get_logger(__name__)


class OutboxWorker:
    """Worker for processing outbox events."""

    def __init__(self):
        self.running = False
        self.session: AsyncSession | None = None
        self.retry_delays = [1, 2, 4, 8, 16]  # Exponential backoff

    async def start(self):
        """Start the outbox worker."""
        logger.info("Starting outbox worker")
        self.running = True

        while self.running:
            try:
                await self._process_events()
                await asyncio.sleep(5)  # Poll every 5 seconds
            except Exception as e:
                logger.error("Error in outbox worker", error=str(e))
                await asyncio.sleep(10)  # Wait longer on error

    async def stop(self):
        """Stop the outbox worker."""
        logger.info("Stopping outbox worker")
        self.running = False

        if self.session:
            await self.session.close()

    async def _process_events(self):
        """Process pending outbox events."""
        async with AsyncSessionLocal() as session:
            repo = OutboxRepository(session)

            # Get pending events
            events = await repo.get_pending_events(limit=50)

            if not events:
                return

            logger.info("Processing outbox events", count=len(events))

            for event in events:
                with log_context():
                    await self._process_event(session, repo, event)

            await session.commit()

    async def _process_event(self, session: AsyncSession, repo: OutboxRepository, event):
        """Process a single outbox event."""
        logger.info(
            "Processing outbox event",
            event_id=str(event.id),
            event_type=event.event_type,
            attempts=event.attempts
        )

        try:
            if event.event_type == "order.created":
                await self._handle_order_created(event)
            else:
                logger.warning("Unknown event type", event_type=event.event_type)
                return

            # Mark as sent
            await repo.mark_as_sent(event.id)
            logger.info("Event processed successfully", event_id=str(event.id))

        except Exception as e:
            logger.error(
                "Failed to process event",
                event_id=str(event.id),
                error=str(e),
                attempts=event.attempts
            )

            # Calculate next retry time with exponential backoff
            delay_index = min(event.attempts, len(self.retry_delays) - 1)
            delay_seconds = self.retry_delays[delay_index]
            next_attempt_at = datetime.utcnow() + timedelta(seconds=delay_seconds)

            await repo.mark_as_failed(
                event.id,
                next_attempt_at,
                max_attempts=settings.outbox_retry_attempts
            )

    async def _handle_order_created(self, event):
        """Handle order.created event by initiating payment."""
        try:
            payload = safe_json_loads(event.payload_json)
            order_id = payload["order_id"]
            total = payload["total"]

            logger.info(
                "Handling order created event",
                order_id=order_id,
                total=total
            )

            # Create payment request
            payment_request = PaymentRequest(
                order_id=order_id,
                amount=total,
                currency="USD"
            )

            # Call fake payment endpoint
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "http://localhost:8000/payments/_fake_payments",
                    json=payment_request.model_dump(mode='json'),
                    headers={"Content-Type": "application/json"},
                    timeout=30.0
                )
                response.raise_for_status()

                payment_data = response.json()

            logger.info(
                "Payment initiated successfully",
                order_id=order_id,
                payment_id=payment_data["payment_id"]
            )

        except Exception as e:
            logger.error("Failed to handle order created event", error=str(e))
            raise


async def run_outbox_worker():
    """Run the outbox worker."""
    worker = OutboxWorker()
    try:
        await worker.start()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    finally:
        await worker.stop()


if __name__ == "__main__":
    # Run worker directly
    asyncio.run(run_outbox_worker())
