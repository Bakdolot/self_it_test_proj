"""Idempotency repository."""

import hashlib
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import IdempotencyKeyConflictError
from app.core.logging import get_logger
from app.db.models import IdempotencyKey
from app.repositories.base import BaseRepository

logger = get_logger(__name__)


class IdempotencyRepository(BaseRepository[IdempotencyKey]):
    """Repository for idempotency key operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(IdempotencyKey, session)

    def _hash_request(self, request_data: str) -> str:
        """Hash request data for comparison."""
        return hashlib.sha256(request_data.encode()).hexdigest()

    async def get_by_key(self, key: str) -> IdempotencyKey | None:
        """Get idempotency key record."""
        logger.info("Getting idempotency key", key=key)
        result = await self.session.execute(
            select(IdempotencyKey).where(IdempotencyKey.key == key)
        )
        return result.scalar_one_or_none()

    async def create_idempotency_key(
        self,
        key: str,
        request_data: str,
        order_id: uuid.UUID
    ) -> IdempotencyKey:
        """Create idempotency key record."""
        request_hash = self._hash_request(request_data)

        logger.info("Creating idempotency key", key=key, order_id=str(order_id))

        try:
            return await self.create(
                key=key,
                request_hash=request_hash,
                order_id=order_id
            )
        except IntegrityError:
            logger.error("Idempotency key already exists", key=key)
            raise IdempotencyKeyConflictError("Idempotency key already exists")

    async def check_idempotency(
        self,
        key: str,
        request_data: str
    ) -> uuid.UUID | None:
        """Check if request is idempotent and return order ID if exists."""
        logger.info("Checking idempotency", key=key)

        existing = await self.get_by_key(key)
        if not existing:
            return None

        request_hash = self._hash_request(request_data)

        if existing.request_hash != request_hash:
            logger.error(
                "Idempotency key conflict - different request data",
                key=key,
                existing_hash=existing.request_hash,
                new_hash=request_hash
            )
            raise IdempotencyKeyConflictError(
                "Idempotency key already used with different request data"
            )

        logger.info("Request is idempotent", key=key, order_id=str(existing.order_id))
        return existing.order_id
