

from datetime import datetime, timedelta

import redis.asyncio as redis

from app.core.config import settings
from app.core.exceptions import RateLimitExceededError
from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimitService:
    """Rate limiting service using sliding window."""

    def __init__(self) -> None:
        self.redis: redis.Redis | None = None

    async def init_redis(self) -> None:
        """Initialize Redis connection."""
        if not self.redis:
            self.redis = redis.from_url(settings.redis_url)

    async def close(self) -> None:
        """Close Redis connection."""
        if self.redis:
            await self.redis.aclose()

    async def check_rate_limit(
        self,
        key: str,
        limit: int | None = None,
        window_seconds: int | None = None
    ) -> bool:
        """
        Check rate limit using sliding window algorithm.
        Returns True if request is allowed, False if rate limited.
        """
        if not limit:
            limit = settings.rate_limit_requests
        if not window_seconds:
            window_seconds = settings.rate_limit_window

        await self.init_redis()

        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)

        # Use a sliding window with Redis sorted sets
        redis_key = f"rate_limit:{key}"

        assert self.redis is not None
        async with self.redis.pipeline() as pipe:
            # Remove old entries
            await pipe.zremrangebyscore(
                redis_key,
                0,
                window_start.timestamp()
            )

            # Count current requests in window
            await pipe.zcard(redis_key)

            # Execute pipeline
            results = await pipe.execute()
            current_count = results[1] if len(results) > 1 else 0

            logger.info(
                "Rate limit check",
                key=key,
                current_count=current_count,
                limit=limit,
                window_seconds=window_seconds
            )

            if current_count >= limit:
                logger.warning("Rate limit exceeded", key=key, count=current_count, limit=limit)
                return False

            # Add current request
            await self.redis.zadd(redis_key, {str(now.timestamp()): now.timestamp()})
            await self.redis.expire(redis_key, window_seconds)

            return True

    async def enforce_rate_limit(
        self,
        key: str,
        limit: int | None = None,
        window_seconds: int | None = None
    ) -> None:
        """
        Enforce rate limit - raises RateLimitExceededError if limit exceeded.
        """
        if not await self.check_rate_limit(key, limit, window_seconds):
            raise RateLimitExceededError(
                f"Rate limit exceeded for key: {key}",
                details={
                    "limit": limit or settings.rate_limit_requests,
                    "window_seconds": window_seconds or settings.rate_limit_window
                }
            )

    async def get_remaining_requests(
        self,
        key: str,
        limit: int | None = None,
        window_seconds: int | None = None
    ) -> int:
        """Get remaining requests in current window."""
        if not limit:
            limit = settings.rate_limit_requests
        if not window_seconds:
            window_seconds = settings.rate_limit_window

        await self.init_redis()

        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)

        redis_key = f"rate_limit:{key}"

        # Remove old entries and count current
        assert self.redis is not None
        async with self.redis.pipeline() as pipe:
            await pipe.zremrangebyscore(
                redis_key,
                0,
                window_start.timestamp()
            )
            await pipe.zcard(redis_key)
            results = await pipe.execute()

            current_count = results[1] if len(results) > 1 else 0
            remaining = max(0, limit - current_count)

            return remaining

    async def reset_rate_limit(self, key: str) -> None:
        """Reset rate limit for a key."""
        await self.init_redis()
        redis_key = f"rate_limit:{key}"
        assert self.redis is not None
        await self.redis.delete(redis_key)
        logger.info("Rate limit reset", key=key)


# Global instance
rate_limit_service = RateLimitService()
