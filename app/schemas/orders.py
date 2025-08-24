"""Order schemas."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import OrderStatus


class OrderItemCreate(BaseModel):
    """Schema for creating an order item."""

    product_id: uuid.UUID = Field(..., description="Product ID")
    quantity: int = Field(..., gt=0, description="Quantity")


class OrderItem(BaseModel):
    """Order item response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    quantity: int
    price_snapshot: Decimal


class OrderCreate(BaseModel):
    """Schema for creating an order."""

    user_email: EmailStr = Field(..., description="User email")
    items: list[OrderItemCreate] = Field(..., min_length=1, description="Order items")


class Order(BaseModel):
    """Order response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_email: str
    status: OrderStatus
    items_total: Decimal
    payment_id: str | None = None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItem] = []


class OrderCancel(BaseModel):
    """Schema for canceling an order."""

    reason: str | None = Field(None, max_length=500, description="Cancellation reason")
