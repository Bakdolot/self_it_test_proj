import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    InsufficientStockError,
    InvalidOrderStatusError,
    OrderNotFoundError,
    ProductNotFoundError,
)
from app.core.json_encoder import safe_json_dumps
from app.core.logging import get_logger
from app.db.models import OrderStatus
from app.repositories.idempotency import IdempotencyRepository
from app.repositories.orders import OrderRepository
from app.repositories.outbox import OutboxRepository
from app.repositories.products import ProductRepository
from app.schemas.orders import Order, OrderCancel, OrderCreate

logger = get_logger(__name__)


class OrderService:
    """Service for order operations."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.order_repo = OrderRepository(session)
        self.product_repo = ProductRepository(session)
        self.outbox_repo = OutboxRepository(session)
        self.idempotency_repo = IdempotencyRepository(session)

    async def create_order(
        self, order_data: OrderCreate, idempotency_key: str
    ) -> Order:
        """Create a new order with idempotency check."""
        logger.info(
            "Creating order",
            user_email=order_data.user_email,
            items_count=len(order_data.items),
            idempotency_key=idempotency_key,
        )

        # Check idempotency
        request_data = order_data.model_dump_json()
        existing_order_id = await self.idempotency_repo.check_idempotency(
            idempotency_key, request_data
        )

        if existing_order_id:
            logger.info(
                "Returning existing order due to idempotency",
                order_id=str(existing_order_id),
            )
            return await self.get_order(existing_order_id)

        # Validate products and calculate total
        items_data = []
        total_amount = Decimal("0")

        for item in order_data.items:
            product = await self.product_repo.get_by_id(item.product_id)
            if not product:
                raise ProductNotFoundError(f"Product {item.product_id} not found")

            if not product.is_active:
                raise ProductNotFoundError(f"Product {item.product_id} is not active")

            # Reserve stock atomically
            if not await self.product_repo.reserve_stock(
                item.product_id, item.quantity
            ):
                raise InsufficientStockError(
                    f"Insufficient stock for product {item.product_id}"
                )

            item_total = Decimal(str(product.price)) * item.quantity
            total_amount += item_total

            items_data.append(
                {
                    "product_id": item.product_id,
                    "quantity": item.quantity,
                    "price_snapshot": float(product.price),
                }
            )

        # Create order
        try:
            db_order = await self.order_repo.create_order(
                user_email=order_data.user_email,
                items_data=items_data,
                items_total=float(total_amount),
            )

            # Update status to reserved since we reserved stock
            await self.order_repo.update_order_status(db_order.id, OrderStatus.RESERVED)

            # Create idempotency record
            await self.idempotency_repo.create_idempotency_key(
                idempotency_key, request_data, db_order.id
            )

            # Create outbox event
            event_payload = {
                "order_id": str(db_order.id),
                "user_email": order_data.user_email,
                "total": float(total_amount),
                "items": [
                    {
                        "product_id": str(item["product_id"]),
                        "quantity": item["quantity"],
                        "price": float(str(item["price_snapshot"]))
                        if item["price_snapshot"] is not None
                        else 0.0,
                    }
                    for item in items_data
                ],
            }

            logger.debug("Creating outbox event", event_payload=event_payload)

            await self.outbox_repo.create_event(
                event_type="order.created", payload_json=safe_json_dumps(event_payload)
            )

            await self.session.commit()

            # Refresh order with items
            order_with_items = await self.order_repo.get_order_with_items(db_order.id)

            logger.info("Order created successfully", order_id=str(db_order.id))
            return Order.model_validate(order_with_items)

        except Exception as e:
            # Release reserved stock on error
            for item_data in items_data:
                await self.product_repo.release_stock(
                    uuid.UUID(str(item_data["product_id"])),
                    int(str(item_data["quantity"])),
                )
            await self.session.rollback()
            raise e

    async def get_order(self, order_id: uuid.UUID) -> Order:
        """Get order by ID."""
        logger.info("Getting order", order_id=str(order_id))

        db_order = await self.order_repo.get_order_with_items(order_id)
        if not db_order:
            raise OrderNotFoundError(f"Order with ID {order_id} not found")

        return Order.model_validate(db_order)

    async def cancel_order(
        self, order_id: uuid.UUID, cancel_data: OrderCancel | None = None
    ) -> Order:
        """Cancel an order."""
        logger.info("Canceling order", order_id=str(order_id))

        # Check if order can be canceled
        if not await self.order_repo.can_cancel_order(order_id):
            order = await self.order_repo.get_by_id(order_id)
            if not order:
                raise OrderNotFoundError(f"Order with ID {order_id} not found")
            raise InvalidOrderStatusError(
                f"Cannot cancel order in status {order.status.value}"
            )

        # Get order items to release stock
        order_items = await self.order_repo.get_order_items(order_id)

        # Release stock
        for item in order_items:
            await self.product_repo.release_stock(item.product_id, item.quantity)

        # Update order status
        await self.order_repo.update_order_status(order_id, OrderStatus.CANCELED)

        await self.session.commit()

        # Return updated order
        return await self.get_order(order_id)

    async def update_order_payment(
        self, order_id: uuid.UUID, payment_id: str, success: bool
    ) -> Order:
        """Update order after payment processing."""
        logger.info(
            "Updating order payment",
            order_id=str(order_id),
            payment_id=payment_id,
            success=success,
        )

        order = await self.order_repo.get_by_id(order_id)
        if not order:
            raise OrderNotFoundError(f"Order with ID {order_id} not found")

        if success:
            # Payment successful
            await self.order_repo.update_order_status(
                order_id, OrderStatus.PAID, payment_id
            )
        else:
            # Payment failed - release stock and cancel order
            order_items = await self.order_repo.get_order_items(order_id)
            for item in order_items:
                await self.product_repo.release_stock(item.product_id, item.quantity)

            await self.order_repo.update_order_status(order_id, OrderStatus.CANCELED)

        await self.session.commit()
        return await self.get_order(order_id)

    async def get_orders_by_user(self, user_email: str, limit: int = 20) -> list[Order]:
        """Get orders by user email."""
        logger.info("Getting orders by user", user_email=user_email, limit=limit)

        db_orders = await self.order_repo.get_orders_by_user(user_email, limit)
        return [Order.model_validate(order) for order in db_orders]
