"""Product schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ProductBase(BaseModel):
    """Base product schema."""

    name: str = Field(..., max_length=255, description="Product name")
    price: Decimal = Field(..., gt=0, description="Product price")
    stock: int = Field(..., ge=0, description="Stock quantity")
    is_active: bool = Field(default=True, description="Is product active")


class ProductCreate(ProductBase):
    """Schema for creating a product."""

    pass


class ProductUpdate(BaseModel):
    """Schema for updating a product."""

    price: Decimal | None = Field(None, gt=0, description="Product price")
    stock: int | None = Field(None, ge=0, description="Stock quantity")
    is_active: bool | None = Field(None, description="Is product active")


class Product(ProductBase):
    """Product response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class ProductList(BaseModel):
    """Product list response schema."""

    items: list[Product]
    cursor: str | None = None
    has_more: bool = False
