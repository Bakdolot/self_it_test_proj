"""Outbox repository."""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import and_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models import Outbox, OutboxStatus
from app.repositories.base import BaseRepository

logger = get_logger(__name__)


class OutboxRepository(BaseRepository[Outbox]):
    """Repository for outbox pattern operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Outbox, session)

    async def create_event(
        self,
        event_type: str,
        payload_json: str,
        delay_seconds: int | None = None
    ) -> Outbox:
        """Create a new outbox event."""
        logger.info("Creating outbox event", event_type=event_type)

        next_attempt_at = None
        if delay_seconds:
            next_attempt_at = datetime.utcnow() + timedelta(seconds=delay_seconds)

        return await self.create(
            event_type=event_type,
            payload_json=payload_json,
            status=OutboxStatus.PENDING,
            attempts=0,
            next_attempt_at=next_attempt_at
        )

    async def get_pending_events(self, limit: int = 100) -> list[Outbox]:
        """Get pending events ready for processing."""
        logger.info("Getting pending outbox events", limit=limit)

        now = datetime.utcnow()
        result = await self.session.execute(
            select(Outbox)
            .where(
                and_(
                    Outbox.status == OutboxStatus.PENDING,
                    (Outbox.next_attempt_at.is_(None) | (Outbox.next_attempt_at <= now))
                )
            )
            .order_by(Outbox.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def mark_as_sent(self, event_id: uuid.UUID) -> bool:
        """Mark event as successfully sent."""
        logger.info("Marking outbox event as sent", event_id=str(event_id))

        result = await self.session.execute(
            update(Outbox)
            .where(Outbox.id == event_id)
            .values(status=OutboxStatus.SENT)
        )
        return result.rowcount > 0

    async def mark_as_failed(
        self,
        event_id: uuid.UUID,
        next_attempt_at: datetime | None = None,
        max_attempts: int = 5
    ) -> bool:
        """Mark event as failed and schedule retry or mark as dead."""
        logger.info("Marking outbox event as failed", event_id=str(event_id))

        # Get current event
        event = await self.get_by_id(event_id)
        if not event:
            return False

        new_attempts = event.attempts + 1

        if new_attempts >= max_attempts:
            # Mark as dead
            logger.warning(
                "Outbox event marked as dead after max attempts",
                event_id=str(event_id),
                attempts=new_attempts
            )
            await self.session.execute(
                update(Outbox)
                .where(Outbox.id == event_id)
                .values(
                    status=OutboxStatus.DEAD,
                    attempts=new_attempts,
                    next_attempt_at=None
                )
            )
        else:
            # Schedule retry
            logger.info(
                "Scheduling outbox event retry",
                event_id=str(event_id),
                attempts=new_attempts,
                next_attempt_at=next_attempt_at
            )
            await self.session.execute(
                update(Outbox)
                .where(Outbox.id == event_id)
                .values(
                    attempts=new_attempts,
                    next_attempt_at=next_attempt_at
                )
            )

        return True

    async def get_dead_events(self, limit: int = 100) -> list[Outbox]:
        """Get dead events for inspection."""
        logger.info("Getting dead outbox events", limit=limit)

        result = await self.session.execute(
            select(Outbox)
            .where(Outbox.status == OutboxStatus.DEAD)
            .order_by(Outbox.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_status(self, status: OutboxStatus) -> int:
        """Count events by status."""
        return await self.count(status=status)
