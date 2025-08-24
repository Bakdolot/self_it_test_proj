"""Product repository."""

import base64
import json
import uuid
from datetime import datetime

from sqlalchemy import and_, asc, desc, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProductNotFoundError
from app.core.logging import get_logger
from app.db.models import Product
from app.repositories.base import BaseRepository

logger = get_logger(__name__)


class ProductRepository(BaseRepository[Product]):
    """Repository for product operations."""

    def __init__(self, session: AsyncSession):
        super().__init__(Product, session)

    async def get_by_name(self, name: str) -> Product | None:
        """Get product by name."""
        logger.info("Getting product by name", name=name)
        result = await self.session.execute(select(Product).where(Product.name == name))
        return result.scalar_one_or_none()

    async def create_product(
        self, name: str, price: float, stock: int, is_active: bool = True
    ) -> Product:
        """Create a new product."""
        try:
            return await self.create(
                name=name, price=price, stock=stock, is_active=is_active
            )
        except IntegrityError as e:
            logger.error("Product name already exists", name=name, error=str(e))
            raise ValueError(f"Product with name '{name}' already exists")

    async def update_product(self, product_id: uuid.UUID, **kwargs) -> Product:
        """Update product."""
        product = await self.get_by_id(product_id)
        if not product:
            raise ProductNotFoundError(f"Product with ID {product_id} not found")

        updated_product = await self.update(product_id, **kwargs)
        if not updated_product:
            raise ProductNotFoundError(
                f"Product with ID {product_id} not found after update"
            )
        return updated_product

    async def search_products(
        self,
        query: str | None = None,
        is_active: bool | None = None,
        limit: int = 20,
        cursor: str | None = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> list[Product]:
        """Search products with filters and cursor-based pagination."""
        logger.info(
            "Searching products",
            query=query,
            is_active=is_active,
            limit=limit,
            cursor=cursor,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        stmt = select(Product)

        # Apply filters
        conditions = []
        if query:
            conditions.append(Product.name.ilike(f"%{query}%"))
        if is_active is not None:
            conditions.append(Product.is_active.is_(is_active))

        if conditions:
            stmt = stmt.where(and_(*conditions))

        # Apply cursor-based pagination
        if cursor:
            try:
                # Decode base64 cursor
                cursor_data = json.loads(base64.b64decode(cursor).decode())
                cursor_id = uuid.UUID(cursor_data["id"])
                cursor_sort_value = cursor_data["sort_field"]

                # Convert cursor sort value to appropriate type
                sort_field = getattr(Product, sort_by)
                if sort_by in ["created_at", "updated_at"]:
                    cursor_sort_value = datetime.fromisoformat(cursor_sort_value)
                elif sort_by == "price":
                    cursor_sort_value = float(cursor_sort_value)
                elif sort_by == "stock":
                    cursor_sort_value = int(cursor_sort_value)

                # Apply cursor condition
                if sort_order == "desc":
                    stmt = stmt.where(
                        or_(
                            sort_field < cursor_sort_value,
                            and_(
                                sort_field == cursor_sort_value, Product.id < cursor_id
                            ),
                        )
                    )
                else:
                    stmt = stmt.where(
                        or_(
                            sort_field > cursor_sort_value,
                            and_(
                                sort_field == cursor_sort_value, Product.id > cursor_id
                            ),
                        )
                    )

            except (ValueError, AttributeError, KeyError, json.JSONDecodeError) as e:
                logger.warning("Invalid cursor provided", cursor=cursor, error=str(e))

        # Apply sorting with stable ordering (secondary sort by id)
        sort_field = getattr(Product, sort_by)
        if sort_order == "desc":
            stmt = stmt.order_by(desc(sort_field), desc(Product.id))
        else:
            stmt = stmt.order_by(asc(sort_field), asc(Product.id))

        stmt = stmt.limit(limit + 1)  # Fetch one extra to check if there are more

        result = await self.session.execute(stmt)
        products = list(result.scalars().all())

        return products

    async def reserve_stock(self, product_id: uuid.UUID, quantity: int) -> bool:
        """Reserve stock for a product atomically."""
        logger.info("Reserving stock", product_id=str(product_id), quantity=quantity)

        # Get product with lock
        result = await self.session.execute(
            select(Product).where(Product.id == product_id).with_for_update()
        )
        product = result.scalar_one_or_none()

        if not product:
            logger.error(
                "Product not found for stock reservation", product_id=str(product_id)
            )
            return False

        if not product.is_active:
            logger.error("Product is not active", product_id=str(product_id))
            return False

        if product.stock < quantity:
            logger.error(
                "Insufficient stock",
                product_id=str(product_id),
                available=product.stock,
                requested=quantity,
            )
            return False

        # Update stock
        product.stock -= quantity
        await self.session.flush()

        logger.info(
            "Stock reserved successfully",
            product_id=str(product_id),
            quantity=quantity,
            remaining=product.stock,
        )
        return True

    async def release_stock(self, product_id: uuid.UUID, quantity: int) -> bool:
        """Release reserved stock back to product."""
        logger.info("Releasing stock", product_id=str(product_id), quantity=quantity)

        result = await self.session.execute(
            select(Product).where(Product.id == product_id).with_for_update()
        )
        product = result.scalar_one_or_none()

        if not product:
            logger.error(
                "Product not found for stock release", product_id=str(product_id)
            )
            return False

        # Return stock
        product.stock += quantity
        await self.session.flush()

        logger.info(
            "Stock released successfully",
            product_id=str(product_id),
            quantity=quantity,
            total=product.stock,
        )
        return True
