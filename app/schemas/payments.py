"""Payment schemas."""

import uuid
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class PaymentStatus(str, Enum):
    """Payment status enumeration."""

    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"


class PaymentRequest(BaseModel):
    """Payment request schema."""

    order_id: uuid.UUID = Field(..., description="Order ID")
    amount: Decimal = Field(..., gt=0, description="Payment amount")
    currency: str = Field(default="USD", description="Currency code")


class PaymentResponse(BaseModel):
    """Payment response schema."""

    payment_id: str = Field(..., description="Payment ID")
    status: PaymentStatus = Field(..., description="Payment status")
    order_id: uuid.UUID = Field(..., description="Order ID")
    amount: Decimal = Field(..., description="Payment amount")


class PaymentWebhook(BaseModel):
    """Payment webhook schema."""

    payment_id: str = Field(..., description="Payment ID")
    status: PaymentStatus = Field(..., description="Payment status")
    order_id: uuid.UUID | None = Field(None, description="Order ID")
    amount: Decimal | None = Field(None, description="Payment amount")
    failure_reason: str | None = Field(None, description="Failure reason if failed")
