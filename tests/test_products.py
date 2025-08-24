"""Tests for product functionality."""

import base64
import json
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientStockError
from app.schemas.products import ProductCreate
from app.services.products import ProductService


@pytest.mark.asyncio
async def test_create_product_admin(client: AsyncClient, admin_headers, sample_product_data):
    """Test creating a product via admin API."""
    response = await client.post(
        "/admin/products",
        json=sample_product_data,
        headers=admin_headers
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == sample_product_data["name"]
    assert float(data["price"]) == float(sample_product_data["price"])
    assert data["stock"] == sample_product_data["stock"]
    assert data["is_active"] == sample_product_data["is_active"]
    assert "id" in data
    assert "created_at" in data
    assert "updated_at" in data


@pytest.mark.asyncio
async def test_create_product_without_admin_key(client: AsyncClient, sample_product_data):
    """Test creating a product without admin key fails."""
    response = await client.post("/admin/products", json=sample_product_data)

    assert response.status_code == 422  # Missing header


@pytest.mark.asyncio
async def test_create_product_invalid_admin_key(client: AsyncClient, sample_product_data):
    """Test creating a product with invalid admin key fails."""
    response = await client.post(
        "/admin/products",
        json=sample_product_data,
        headers={"X-Admin-Key": "invalid-key"}
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_duplicate_product_name(client: AsyncClient, admin_headers, sample_product_data):
    """Test creating products with duplicate names fails."""
    # Create first product
    response = await client.post(
        "/admin/products",
        json=sample_product_data,
        headers=admin_headers
    )
    assert response.status_code == 201

    # Try to create duplicate
    response = await client.post(
        "/admin/products",
        json=sample_product_data,
        headers=admin_headers
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_update_product(client: AsyncClient, admin_headers, sample_product_data):
    """Test updating a product."""
    # Create product first
    response = await client.post(
        "/admin/products",
        json=sample_product_data,
        headers=admin_headers
    )
    assert response.status_code == 201
    product = response.json()

    # Update product
    update_data = {"price": "149.99", "stock": 5}
    response = await client.patch(
        f"/admin/products/{product['id']}",
        json=update_data,
        headers=admin_headers
    )

    assert response.status_code == 200
    updated_product = response.json()
    assert float(updated_product["price"]) == 149.99
    assert updated_product["stock"] == 5
    assert updated_product["name"] == sample_product_data["name"]  # Unchanged


@pytest.mark.asyncio
async def test_update_nonexistent_product(client: AsyncClient, admin_headers):
    """Test updating a non-existent product fails."""
    fake_id = str(uuid.uuid4())
    response = await client.patch(
        f"/admin/products/{fake_id}",
        json={"price": "99.99"},
        headers=admin_headers
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_products(client: AsyncClient, admin_headers):
    """Test listing products."""
    # Create some products
    products_data = [
        {"name": "Product 1", "price": "10.00", "stock": 5, "is_active": True},
        {"name": "Product 2", "price": "20.00", "stock": 3, "is_active": True},
        {"name": "Product 3", "price": "30.00", "stock": 0, "is_active": False},
    ]

    for product_data in products_data:
        await client.post("/admin/products", json=product_data, headers=admin_headers)

    # List all products
    response = await client.get("/products/")
    assert response.status_code == 200

    data = response.json()
    assert "items" in data
    assert len(data["items"]) == 3


@pytest.mark.asyncio
async def test_list_products_with_filters(client: AsyncClient, admin_headers):
    """Test listing products with filters."""
    # Create some products
    products_data = [
        {"name": "Active Product", "price": "10.00", "stock": 5, "is_active": True},
        {"name": "Inactive Product", "price": "20.00", "stock": 3, "is_active": False},
    ]

    for product_data in products_data:
        await client.post("/admin/products", json=product_data, headers=admin_headers)

    # Filter by active status
    response = await client.get("/products/?is_active=true")
    assert response.status_code == 200

    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["name"] == "Active Product"

    # Search by name
    response = await client.get("/products/?q=Inactive")
    assert response.status_code == 200

    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["name"] == "Inactive Product"


@pytest.mark.asyncio
async def test_product_service_stock_reservation(async_session: AsyncSession):
    """Test stock reservation functionality."""
    service = ProductService(async_session)

    # Create a product
    product_data = ProductCreate(name="Test Product", price="10.00", stock=5)
    product = await service.create_product(product_data)
    await async_session.commit()

    # Reserve stock
    success = await service.reserve_stock(product.id, 3)
    assert success
    await async_session.commit()

    # Check remaining stock
    updated_product = await service.get_product(product.id)
    assert updated_product.stock == 2

    # Try to reserve more than available - should raise exception
    with pytest.raises(InsufficientStockError):
        await service.reserve_stock(product.id, 5)

    # Release stock
    success = await service.release_stock(product.id, 2)
    assert success
    await async_session.commit()

    # Check stock after release
    updated_product = await service.get_product(product.id)
    assert updated_product.stock == 4


@pytest.mark.asyncio
async def test_cursor_pagination(client: AsyncClient, admin_headers):
    """Test cursor-based pagination for products."""
    # Create multiple test products for pagination
    product_names = []
    for i in range(5):
        product_data = {
            "name": f"Pagination Test Product {i+1:02d}",
            "price": 10.0 + i * 5,
            "stock": 10 + i,
            "is_active": True
        }

        response = await client.post(
            "/admin/products",
            json=product_data,
            headers=admin_headers
        )
        assert response.status_code == 201
        product_names.append(product_data["name"])

    # Test first page with limit=2
    response = await client.get("/products/?limit=2&sort_by=created_at&sort_order=desc")
    assert response.status_code == 200

    page1 = response.json()
    assert len(page1["items"]) == 2
    assert page1["has_more"] is True
    assert page1["cursor"] is not None

    # Verify cursor format
    cursor_data = json.loads(base64.b64decode(page1["cursor"]).decode())
    assert "id" in cursor_data
    assert "sort_field" in cursor_data

    # Test second page using cursor
    response = await client.get(
        f"/products/?limit=2&sort_by=created_at&sort_order=desc&cursor={page1['cursor']}"
    )
    assert response.status_code == 200

    page2 = response.json()
    assert len(page2["items"]) <= 2
    assert page2["cursor"] is not None or page2["has_more"] is False

    # Verify no duplicates between pages
    page1_ids = {item["id"] for item in page1["items"]}
    page2_ids = {item["id"] for item in page2["items"]}
    duplicates = page1_ids & page2_ids
    assert len(duplicates) == 0, f"Found duplicates between pages: {duplicates}"

    # Test ascending order
    response = await client.get("/products/?limit=3&sort_by=price&sort_order=asc")
    assert response.status_code == 200

    price_page = response.json()
    prices = [item["price"] for item in price_page["items"]]
    assert prices == sorted(prices), "Items should be sorted by price in ascending order"

    # Test descending order
    response = await client.get("/products/?limit=3&sort_by=price&sort_order=desc")
    assert response.status_code == 200

    desc_page = response.json()
    desc_prices = [item["price"] for item in desc_page["items"]]
    assert desc_prices == sorted(desc_prices, reverse=True), "Items should be sorted by price in descending order"


@pytest.mark.asyncio
async def test_cursor_pagination_edge_cases(client: AsyncClient, admin_headers):
    """Test edge cases for cursor pagination."""
    # Test with invalid cursor
    response = await client.get("/products/?cursor=invalid_cursor")
    assert response.status_code == 200  # Should handle gracefully

    # Test with empty cursor
    response = await client.get("/products/?cursor=")
    assert response.status_code == 200

    # Test with malformed base64 cursor
    invalid_cursor = "not_base64!!!"
    response = await client.get(f"/products/?cursor={invalid_cursor}")
    assert response.status_code == 200  # Should handle gracefully

    # Test pagination beyond available items (max limit is 100)
    response = await client.get("/products/?limit=100")
    assert response.status_code == 200
    page = response.json()
    assert page["has_more"] is False
    assert page["cursor"] is None


@pytest.mark.asyncio
async def test_cursor_pagination_different_sort_fields(client: AsyncClient, admin_headers):
    """Test cursor pagination with different sort fields."""
    # Create products with different attributes
    products_data = [
        {"name": "Alpha Product", "price": 50.0, "stock": 5},
        {"name": "Beta Product", "price": 30.0, "stock": 10},
        {"name": "Gamma Product", "price": 70.0, "stock": 3},
    ]

    for product_data in products_data:
        product_data["is_active"] = True
        response = await client.post(
            "/admin/products",
            json=product_data,
            headers=admin_headers
        )
        assert response.status_code == 201

    # Test pagination by name
    response = await client.get("/products/?limit=2&sort_by=name&sort_order=asc")
    assert response.status_code == 200
    name_page = response.json()
    names = [item["name"] for item in name_page["items"]]
    assert names == sorted(names), "Should be sorted by name"

    # Test pagination by stock
    response = await client.get("/products/?limit=2&sort_by=stock&sort_order=desc")
    assert response.status_code == 200
    stock_page = response.json()
    stocks = [item["stock"] for item in stock_page["items"]]
    assert stocks == sorted(stocks, reverse=True), "Should be sorted by stock descending"

    # Test cursor continuation with stock sorting
    if stock_page["has_more"] and stock_page["cursor"]:
        response = await client.get(
            f"/products/?limit=2&sort_by=stock&sort_order=desc&cursor={stock_page['cursor']}"
        )
        assert response.status_code == 200
        next_page = response.json()

        # Verify no duplicates
        page1_ids = {item["id"] for item in stock_page["items"]}
        page2_ids = {item["id"] for item in next_page["items"]}
        assert len(page1_ids & page2_ids) == 0
