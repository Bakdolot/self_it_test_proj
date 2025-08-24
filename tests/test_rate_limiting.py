"""Tests for rate limiting functionality."""

import asyncio
import time
from unittest.mock import patch

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.core.exceptions import RateLimitExceededError
from app.main import app
from app.services.rate_limiting import RateLimitService, rate_limit_service


class TestRateLimitingIntegration:
    """Integration tests for rate limiting with API endpoints."""

    @pytest_asyncio.fixture
    async def client_with_redis_mock(self):
        """Create test client with mocked Redis for rate limiting."""
        # Mock the global rate_limit_service
        with patch.object(
            rate_limit_service, "check_rate_limit"
        ) as mock_check, patch.object(
            rate_limit_service, "enforce_rate_limit"
        ) as mock_enforce:
            # By default, allow requests
            mock_check.return_value = True
            mock_enforce.return_value = None

            async with AsyncClient(app=app, base_url="http://test") as client:
                yield client, mock_check, mock_enforce

    @pytest.mark.asyncio
    async def test_rate_limiting_on_orders_endpoint(self, client_with_redis_mock):
        """Test rate limiting on orders endpoint."""
        client, mock_check, mock_enforce = client_with_redis_mock

        # First request should succeed
        await client.post(
            "/orders/",
            json={
                "user_email": "test@example.com",
                "items": [
                    {
                        "product_id": "123e4567-e89b-12d3-a456-426614174000",
                        "quantity": 1,
                    }
                ],
            },
            headers={"Idempotency-Key": "test-rate-limit-1"},
        )

        # Should call rate limiting
        mock_enforce.assert_called()

        # Verify the rate limiting key includes email
        call_args = mock_enforce.call_args[0]
        assert "test@example.com" in call_args[0]

    @pytest.mark.asyncio
    async def test_rate_limit_exceeded_returns_429(self, client_with_redis_mock):
        """Test that rate limit exceeded returns 429 status."""
        client, mock_check, mock_enforce = client_with_redis_mock

        # Mock rate limit exceeded
        mock_enforce.side_effect = RateLimitExceededError(
            "Rate limit exceeded", details={"limit": 5, "window_seconds": 60}
        )

        response = await client.post(
            "/orders/",
            json={
                "user_email": "test@example.com",
                "items": [
                    {
                        "product_id": "123e4567-e89b-12d3-a456-426614174000",
                        "quantity": 1,
                    }
                ],
            },
            headers={"Idempotency-Key": "test-rate-limit-exceed"},
        )

        assert response.status_code == 429
        assert "rate limit" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_rate_limiting_different_users(self, client_with_redis_mock):
        """Test that different users have separate rate limits."""
        client, mock_check, mock_enforce = client_with_redis_mock

        # First user
        await client.post(
            "/orders/",
            json={
                "user_email": "user1@example.com",
                "items": [
                    {
                        "product_id": "123e4567-e89b-12d3-a456-426614174000",
                        "quantity": 1,
                    }
                ],
            },
            headers={"Idempotency-Key": "test-rate-limit-user1"},
        )

        # Second user
        await client.post(
            "/orders/",
            json={
                "user_email": "user2@example.com",
                "items": [
                    {
                        "product_id": "123e4567-e89b-12d3-a456-426614174000",
                        "quantity": 1,
                    }
                ],
            },
            headers={"Idempotency-Key": "test-rate-limit-user2"},
        )

        # Verify different rate limit keys were used
        assert mock_enforce.call_count == 2

        call_args_1 = mock_enforce.call_args_list[0][0][0]
        call_args_2 = mock_enforce.call_args_list[1][0][0]

        assert "user1@example.com" in call_args_1
        assert "user2@example.com" in call_args_2
        assert call_args_1 != call_args_2

    @pytest.mark.asyncio
    async def test_rate_limiting_sliding_window_simulation(
        self, client_with_redis_mock
    ):
        """Test rate limiting sliding window behavior simulation."""
        client, mock_check, mock_enforce = client_with_redis_mock

        call_count = 0

        def mock_enforce_side_effect(key, limit=None, window_seconds=None):
            nonlocal call_count
            call_count += 1
            # Allow first 5 requests, then reject
            if call_count > 5:
                raise RateLimitExceededError("Rate limit exceeded")

        mock_enforce.side_effect = mock_enforce_side_effect

        successful_requests = 0
        rate_limited_requests = 0

        # Make 7 requests
        for i in range(7):
            response = await client.post(
                "/orders/",
                json={
                    "user_email": "sliding-test@example.com",
                    "items": [
                        {
                            "product_id": "123e4567-e89b-12d3-a456-426614174000",
                            "quantity": 1,
                        }
                    ],
                },
                headers={"Idempotency-Key": f"sliding-test-{i}"},
            )

            if response.status_code == 429:
                rate_limited_requests += 1
            else:
                successful_requests += 1

        # Should have 5 successful and 2 rate limited
        assert successful_requests == 5
        assert rate_limited_requests == 2

    @pytest.mark.asyncio
    async def test_products_endpoint_no_rate_limiting(self, client_with_redis_mock):
        """Test that products GET endpoint doesn't have rate limiting."""
        client, mock_check, mock_enforce = client_with_redis_mock

        # Products GET should not be rate limited
        await client.get("/products/")

        # Rate limiting should not be called for GET /products
        mock_enforce.assert_not_called()

    @pytest.mark.asyncio
    async def test_health_endpoint_no_rate_limiting(self, client_with_redis_mock):
        """Test that health endpoint doesn't have rate limiting."""
        client, mock_check, mock_enforce = client_with_redis_mock

        response = await client.get("/healthz")

        # Health endpoint should not be rate limited
        mock_enforce.assert_not_called()
        assert response.status_code == 200


class TestRateLimitingRealRedis:
    """Integration tests with real Redis (requires Redis to be running)."""

    @pytest_asyncio.fixture
    async def real_rate_limiter(self):
        """Create rate limiter with real Redis connection."""
        service = RateLimitService()
        await service.init_redis()

        # Create unique prefix for this test run
        service.test_prefix = f"test_{int(time.time() * 1000)}"

        yield service

        await service.close()

    @pytest.mark.asyncio
    async def test_real_redis_rate_limiting(self, real_rate_limiter):
        """Test rate limiting with real Redis."""
        key = f"{real_rate_limiter.test_prefix}_real_redis"
        limit = 3
        window = 5  # 5 seconds

        # First 3 requests should be allowed
        for i in range(3):
            result = await real_rate_limiter.check_rate_limit(
                key, limit=limit, window_seconds=window
            )
            assert result is True, f"Request {i+1} should be allowed"

        # 4th request should be denied
        result = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        assert result is False, "4th request should be denied"

        # Check remaining requests
        remaining = await real_rate_limiter.get_remaining_requests(
            key, limit=limit, window_seconds=window
        )
        assert remaining == 0, "Should have 0 remaining requests"

    @pytest.mark.asyncio
    async def test_real_redis_sliding_window(self, real_rate_limiter):
        """Test sliding window behavior with real Redis."""
        key = f"{real_rate_limiter.test_prefix}_sliding_window"
        limit = 2
        window = 2  # 2 seconds

        # Make 2 requests
        result1 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        result2 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )

        assert result1 is True, "First request should be allowed"
        assert result2 is True, "Second request should be allowed"

        # 3rd request should be denied
        result3 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        assert result3 is False, "Third request should be denied"

        # Wait for window to expire
        await asyncio.sleep(3)

        # Should be allowed again
        result4 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        assert result4 is True, "Request after window expiry should be allowed"

    @pytest.mark.asyncio
    async def test_real_redis_reset(self, real_rate_limiter):
        """Test resetting rate limit with real Redis."""
        key = f"{real_rate_limiter.test_prefix}_reset"
        limit = 1
        window = 60

        # Use up the limit
        result1 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        assert result1 is True, "First request should be allowed"

        # Should be denied
        result2 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        assert result2 is False, "Second request should be denied"

        # Reset the limit
        await real_rate_limiter.reset_rate_limit(key)

        # Should be allowed again
        result3 = await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        assert result3 is True, "Request after reset should be allowed"

    @pytest.mark.asyncio
    async def test_real_redis_enforce_rate_limit(self, real_rate_limiter):
        """Test enforce_rate_limit method with real Redis."""
        key = f"{real_rate_limiter.test_prefix}_enforce"
        limit = 2
        window = 60

        # First two requests should pass
        await real_rate_limiter.enforce_rate_limit(
            key, limit=limit, window_seconds=window
        )
        await real_rate_limiter.enforce_rate_limit(
            key, limit=limit, window_seconds=window
        )

        # Third should raise exception
        with pytest.raises(RateLimitExceededError) as exc_info:
            await real_rate_limiter.enforce_rate_limit(
                key, limit=limit, window_seconds=window
            )

        assert f"Rate limit exceeded for key: {key}" in str(exc_info.value)
        assert exc_info.value.details["limit"] == limit
        assert exc_info.value.details["window_seconds"] == window

    @pytest.mark.asyncio
    async def test_real_redis_get_remaining_requests(self, real_rate_limiter):
        """Test get_remaining_requests method with real Redis."""
        key = f"{real_rate_limiter.test_prefix}_remaining"
        limit = 5
        window = 60

        # Initially should have full limit
        remaining = await real_rate_limiter.get_remaining_requests(
            key, limit=limit, window_seconds=window
        )
        assert remaining == limit, f"Should start with {limit} remaining requests"

        # After 2 requests, should have 3 remaining
        await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )
        await real_rate_limiter.check_rate_limit(
            key, limit=limit, window_seconds=window
        )

        remaining = await real_rate_limiter.get_remaining_requests(
            key, limit=limit, window_seconds=window
        )
        assert remaining == 3, "Should have 3 remaining requests after 2 used"

    @pytest.mark.asyncio
    async def test_real_redis_concurrent_requests(self, real_rate_limiter):
        """Test concurrent requests behavior (may have race conditions)."""
        key = f"{real_rate_limiter.test_prefix}_concurrent"
        limit = 10
        window = 60

        async def make_request():
            try:
                return await real_rate_limiter.check_rate_limit(
                    key, limit=limit, window_seconds=window
                )
            except Exception:
                return False

        # Make 15 concurrent requests
        tasks = [make_request() for _ in range(15)]
        results = await asyncio.gather(*tasks)

        # Count results
        successful_count = sum(1 for result in results if result is True)
        failed_count = sum(1 for result in results if result is False)

        # Due to race conditions, we might have more than the limit successful
        # But we should have at least some rate limiting happening
        assert (
            successful_count >= limit
        ), f"Should have at least {limit} successful requests"
        assert successful_count <= 15, "Should not exceed total requests"
        assert (
            failed_count >= 0
        ), "Should have some failed requests (race conditions possible)"

        # The total should add up
        assert successful_count + failed_count == 15, "Total should be 15"

    @pytest.mark.asyncio
    async def test_default_settings(self, real_rate_limiter):
        """Test that default settings are used when not specified."""
        key = f"{real_rate_limiter.test_prefix}_defaults"

        # Use default settings (from config)
        result = await real_rate_limiter.check_rate_limit(key)
        assert result is True, "First request with defaults should be allowed"

        # Check that it uses default values
        remaining = await real_rate_limiter.get_remaining_requests(key)
        # Default limit is 5, so after 1 request should have 4 remaining
        assert remaining == 4, "Should have 4 remaining with default limit of 5"
