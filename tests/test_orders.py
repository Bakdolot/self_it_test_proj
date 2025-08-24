"""Tests for order functionality."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.orders import OrderCreate, OrderItemCreate
from app.schemas.products import ProductCreate
from app.services.orders import OrderService
from app.services.products import ProductService


@pytest.mark.asyncio
async def test_create_order_with_idempotency(client: AsyncClient, admin_headers):
    """Test creating an order with idempotency key."""
    # First create a product
    product_data = {
        "name": "Test Product for Order",
        "price": "25.00",
        "stock": 10,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    assert response.status_code == 201
    product = response.json()

    # Create order
    order_data = {
        "user_email": "test@example.com",
        "items": [
            {
                "product_id": product["id"],
                "quantity": 2
            }
        ]
    }

    idempotency_key = "test-order-123"

    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": idempotency_key}
    )

    assert response.status_code == 201
    order1 = response.json()
    assert order1["user_email"] == "test@example.com"
    assert len(order1["items"]) == 1
    assert order1["items"][0]["quantity"] == 2
    assert float(order1["items_total"]) == 50.00  # 25.00 * 2

    # Try to create the same order again with same idempotency key
    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": idempotency_key}
    )

    assert response.status_code == 201
    order2 = response.json()
    assert order1["id"] == order2["id"]  # Should return the same order


@pytest.mark.asyncio
async def test_create_order_idempotency_key_conflict(client: AsyncClient, admin_headers):
    """Test idempotency key conflict with different request data."""
    # Create a product
    product_data = {
        "name": "Test Product for Conflict",
        "price": "30.00",
        "stock": 10,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    assert response.status_code == 201
    product = response.json()

    # Create first order
    order_data1 = {
        "user_email": "test@example.com",
        "items": [{"product_id": product["id"], "quantity": 1}]
    }

    idempotency_key = "conflict-test-456"

    response = await client.post(
        "/orders/",
        json=order_data1,
        headers={"Idempotency-Key": idempotency_key}
    )
    assert response.status_code == 201

    # Try to create different order with same idempotency key
    order_data2 = {
        "user_email": "different@example.com",
        "items": [{"product_id": product["id"], "quantity": 2}]
    }

    response = await client.post(
        "/orders/",
        json=order_data2,
        headers={"Idempotency-Key": idempotency_key}
    )
    assert response.status_code == 409  # Conflict


@pytest.mark.asyncio
async def test_create_order_insufficient_stock(client: AsyncClient, admin_headers):
    """Test creating an order with insufficient stock."""
    # Create a product with limited stock
    product_data = {
        "name": "Limited Stock Product",
        "price": "50.00",
        "stock": 2,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    assert response.status_code == 201
    product = response.json()

    # Try to order more than available
    order_data = {
        "user_email": "test@example.com",
        "items": [{"product_id": product["id"], "quantity": 5}]
    }

    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": "insufficient-stock-test"}
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_concurrent_stock_reservation(async_session: AsyncSession):
    """Test concurrent stock reservation to ensure atomicity."""
    # Create services
    product_service = ProductService(async_session)
    order_service = OrderService(async_session)

    # Create a product with limited stock
    product_data = ProductCreate(name="Concurrent Test Product", price="100.00", stock=1)
    product = await product_service.create_product(product_data)
    await async_session.commit()

    # Create two orders for the same product simultaneously
    order_data1 = OrderCreate(
        user_email="user1@example.com",
        items=[OrderItemCreate(product_id=product.id, quantity=1)]
    )

    order_data2 = OrderCreate(
        user_email="user2@example.com",
        items=[OrderItemCreate(product_id=product.id, quantity=1)]
    )

    # Try to create both orders
    # One should succeed, one should fail due to insufficient stock
    results = []

    try:
        await order_service.create_order(order_data1, "concurrent-test-1")
        results.append("success")
    except Exception:
        results.append("failure")

    try:
        await order_service.create_order(order_data2, "concurrent-test-2")
        results.append("success")
    except Exception:
        results.append("failure")

    # Exactly one should succeed
    assert results.count("success") == 1
    assert results.count("failure") == 1


@pytest.mark.asyncio
async def test_get_order(client: AsyncClient, admin_headers):
    """Test getting an order by ID."""
    # Create product and order first
    product_data = {
        "name": "Get Order Test Product",
        "price": "15.00",
        "stock": 5,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    product = response.json()

    order_data = {
        "user_email": "gettest@example.com",
        "items": [{"product_id": product["id"], "quantity": 1}]
    }

    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": "get-order-test"}
    )
    assert response.status_code == 201
    order = response.json()

    # Get the order
    response = await client.get(f"/orders/{order['id']}")
    assert response.status_code == 200

    retrieved_order = response.json()
    assert retrieved_order["id"] == order["id"]
    assert retrieved_order["user_email"] == "gettest@example.com"


@pytest.mark.asyncio
async def test_get_nonexistent_order(client: AsyncClient):
    """Test getting a non-existent order."""
    fake_id = str(uuid.uuid4())
    response = await client.get(f"/orders/{fake_id}")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_cancel_order(client: AsyncClient, admin_headers):
    """Test canceling an order."""
    # Create product and order first
    product_data = {
        "name": "Cancel Test Product",
        "price": "20.00",
        "stock": 5,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    product = response.json()

    order_data = {
        "user_email": "cancel@example.com",
        "items": [{"product_id": product["id"], "quantity": 2}]
    }

    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": "cancel-order-test"}
    )
    assert response.status_code == 201
    order = response.json()

    # Cancel the order
    response = await client.post(f"/orders/{order['id']}/cancel")
    assert response.status_code == 200

    canceled_order = response.json()
    assert canceled_order["status"] == "canceled"

    # Verify stock was returned
    response = await client.get("/products/")
    products = response.json()["items"]
    test_product = next(p for p in products if p["id"] == product["id"])
    assert test_product["stock"] == 5  # Stock should be restored


@pytest.mark.asyncio
async def test_cancel_nonexistent_order(client: AsyncClient):
    """Test canceling a non-existent order."""
    fake_id = str(uuid.uuid4())
    response = await client.post(f"/orders/{fake_id}/cancel")
    assert response.status_code == 404
