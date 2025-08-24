"""Tests for payment functionality."""

import hashlib
import hmac

import pytest
from httpx import AsyncClient

from app.core.config import settings


@pytest.mark.asyncio
async def test_payment_webhook_success(client: AsyncClient, admin_headers):
    """Test successful payment webhook processing."""
    # Create product and order first
    product_data = {
        "name": "Payment Test Product",
        "price": "40.00",
        "stock": 3,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    product = response.json()

    order_data = {
        "user_email": "payment@example.com",
        "items": [{"product_id": product["id"], "quantity": 1}]
    }

    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": "payment-webhook-test"}
    )
    assert response.status_code == 201
    order = response.json()

    # Simulate successful payment webhook
    webhook_data = {
        "payment_id": "pay_test_success_123",
        "status": "success",
        "order_id": order["id"],
        "amount": "40.00"
    }

    payload = str(webhook_data).replace("'", '"')  # Convert to JSON-like string
    signature = hmac.new(
        settings.payment_webhook_secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()

    response = await client.post(
        "/payments/callback",
        json=webhook_data,
        headers={"X-Signature": f"sha256={signature}"}
    )

    assert response.status_code == 200

    # Verify order status changed to paid
    response = await client.get(f"/orders/{order['id']}")
    updated_order = response.json()
    assert updated_order["status"] == "paid"
    assert updated_order["payment_id"] == "pay_test_success_123"


@pytest.mark.asyncio
async def test_payment_webhook_failure(client: AsyncClient, admin_headers):
    """Test failed payment webhook processing."""
    # Create product and order first
    product_data = {
        "name": "Payment Fail Test Product",
        "price": "25.00",
        "stock": 5,
        "is_active": True
    }

    response = await client.post("/admin/products", json=product_data, headers=admin_headers)
    product = response.json()
    original_stock = product["stock"]  # Remember original stock (5)

    order_data = {
        "user_email": "paymentfail@example.com",
        "items": [{"product_id": product["id"], "quantity": 2}]
    }

    response = await client.post(
        "/orders/",
        json=order_data,
        headers={"Idempotency-Key": "payment-fail-webhook-test"}
    )
    assert response.status_code == 201
    order = response.json()

    # Simulate failed payment webhook
    webhook_data = {
        "payment_id": "pay_test_fail_456",
        "status": "failed",
        "order_id": order["id"],
        "amount": "50.00",
        "failure_reason": "Insufficient funds"
    }

    payload = str(webhook_data).replace("'", '"')
    signature = hmac.new(
        settings.payment_webhook_secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()

    response = await client.post(
        "/payments/callback",
        json=webhook_data,
        headers={"X-Signature": f"sha256={signature}"}
    )

    assert response.status_code == 200

    # Verify order status changed to canceled
    response = await client.get(f"/orders/{order['id']}")
    updated_order = response.json()
    assert updated_order["status"] == "canceled"

    # Verify stock was returned (should be restored to original amount)
    response = await client.get("/products/")
    products = response.json()["items"]
    final_stock = next(p for p in products if p["id"] == product["id"])["stock"]
    assert final_stock == original_stock  # Stock should be restored to original 5


@pytest.mark.asyncio
async def test_payment_webhook_invalid_signature(client: AsyncClient):
    """Test payment webhook with invalid signature."""
    webhook_data = {
        "payment_id": "pay_test_invalid_789",
        "status": "success",
        "order_id": "00000000-0000-0000-0000-000000000001",
        "amount": "100.00"
    }

    # Use wrong signature
    response = await client.post(
        "/payments/callback",
        json=webhook_data,
        headers={"X-Signature": "sha256=invalid_signature"}
    )

    assert response.status_code == 400


@pytest.mark.asyncio
async def test_payment_webhook_missing_signature(client: AsyncClient):
    """Test payment webhook without signature."""
    webhook_data = {
        "payment_id": "pay_test_missing_sig",
        "status": "success",
        "order_id": "00000000-0000-0000-0000-000000000001",
        "amount": "100.00"
    }

    response = await client.post("/payments/callback", json=webhook_data)

    assert response.status_code == 422  # Missing required header


@pytest.mark.asyncio
async def test_fake_payment_endpoint(client: AsyncClient):
    """Test the fake payment endpoint."""
    payment_request = {
        "order_id": "00000000-0000-0000-0000-000000000001",
        "amount": "75.50",
        "currency": "USD"
    }

    response = await client.post("/payments/_fake_payments", json=payment_request)

    assert response.status_code == 200
    data = response.json()
    assert "payment_id" in data
    assert data["status"] == "success"
    assert data["order_id"] == payment_request["order_id"]
    assert data["amount"] == payment_request["amount"]
