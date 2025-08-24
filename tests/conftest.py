"""Test configuration and fixtures."""

import asyncio

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.database import get_db
from app.main import app

# Use test database URL from environment
TEST_DATABASE_URL = settings.database_url


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def async_session():
    """Create async database session for testing."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
    )

    AsyncTestSession = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with AsyncTestSession() as session:
        # Clear database before each test
        await session.execute(text("TRUNCATE TABLE order_items, orders, products, outbox, idempotency_keys RESTART IDENTITY CASCADE"))
        await session.commit()
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def client(async_session):
    """Create test client with database session override."""
    async def get_test_db():
        yield async_session

    app.dependency_overrides[get_db] = get_test_db

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def admin_headers():
    """Admin headers for authenticated requests."""
    return {"X-Admin-Key": settings.admin_secret}


@pytest.fixture
def sample_product_data():
    """Sample product data for testing."""
    return {
        "name": "Test Product",
        "price": "99.99",
        "stock": 10,
        "is_active": True
    }


@pytest.fixture
def sample_order_data():
    """Sample order data for testing."""
    return {
        "user_email": "test@example.com",
        "items": [
            {
                "product_id": "00000000-0000-0000-0000-000000000001",
                "quantity": 2
            }
        ]
    }
