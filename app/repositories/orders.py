"""Order repository."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import OrderNotFoundError
from app.core.logging import get_logger
from app.db.models import Order, OrderItem, OrderStatus
from app.repositories.base import BaseRepository

logger = get_logger(__name__)


class OrderRepository(BaseRepository[Order]):
    """Repository for order operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Order, session)

    async def get_order_with_items(self, order_id: uuid.UUID) -> Order | None:
        """Get order with its items."""
        logger.info("Getting order with items", order_id=str(order_id))
        result = await self.session.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id)
        )
        return result.scalar_one_or_none()

    async def create_order(
        self,
        user_email: str,
        items_data: list[dict[str, Any]],
        items_total: float
    ) -> Order:
        """Create order with items."""
        logger.info(
            "Creating order",
            user_email=user_email,
            items_count=len(items_data),
            total=items_total
        )

        # Create order
        order = Order(
            user_email=user_email,
            status=OrderStatus.CREATED,
            items_total=items_total
        )
        self.session.add(order)
        await self.session.flush()

        # Create order items
        for item_data in items_data:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data["product_id"],
                quantity=item_data["quantity"],
                price_snapshot=item_data["price_snapshot"]
            )
            self.session.add(order_item)

        await self.session.flush()
        await self.session.refresh(order)

        # Load items
        result = await self.session.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order.id)
        )
        order_with_items = result.scalar_one()

        logger.info("Order created successfully", order_id=str(order.id))
        return order_with_items

    async def update_order_status(
        self,
        order_id: uuid.UUID,
        status: OrderStatus,
        payment_id: str | None = None
    ) -> Order:
        """Update order status."""
        logger.info(
            "Updating order status",
            order_id=str(order_id),
            status=status.value,
            payment_id=payment_id
        )

        order = await self.get_by_id(order_id)
        if not order:
            raise OrderNotFoundError(f"Order with ID {order_id} not found")

        update_data = {"status": status.value if hasattr(status, 'value') else status}
        if payment_id:
            update_data["payment_id"] = payment_id

        updated_order = await self.update(order_id, **update_data)
        if not updated_order:
            raise OrderNotFoundError(f"Order with ID {order_id} not found after update")
        return updated_order

    async def get_orders_by_user(self, user_email: str, limit: int = 20) -> list[Order]:
        """Get orders by user email."""
        logger.info("Getting orders by user", user_email=user_email, limit=limit)
        result = await self.session.execute(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.user_email == user_email)
            .order_by(Order.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_orders_by_status(self, status: OrderStatus, limit: int = 100) -> list[Order]:
        """Get orders by status."""
        logger.info("Getting orders by status", status=status.value, limit=limit)
        result = await self.session.execute(
            select(Order)
            .where(Order.status == status)
            .order_by(Order.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def can_cancel_order(self, order_id: uuid.UUID) -> bool:
        """Check if order can be canceled."""
        order = await self.get_by_id(order_id)
        if not order:
            return False

        cancellable_statuses = [
            OrderStatus.CREATED,
            OrderStatus.RESERVED,
            OrderStatus.PAYMENT_PENDING
        ]
        return order.status in cancellable_statuses

    async def get_order_items(self, order_id: uuid.UUID) -> list[OrderItem]:
        """Get order items."""
        logger.info("Getting order items", order_id=str(order_id))
        result = await self.session.execute(
            select(OrderItem).where(OrderItem.order_id == order_id)
        )
        return list(result.scalars().all())
