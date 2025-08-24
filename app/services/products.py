import base64
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientStockError, ProductNotFoundError
from app.core.json_encoder import safe_json_dumps
from app.core.logging import get_logger
from app.repositories.products import ProductRepository
from app.schemas.products import Product, ProductCreate, ProductList, ProductUpdate

logger = get_logger(__name__)


class ProductService:
    """Service for product operations."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def create_product(self, product_data: ProductCreate) -> Product:
        """Create a new product."""
        logger.info("Creating product", name=product_data.name)

        db_product = await self.repository.create_product(
            name=product_data.name,
            price=float(product_data.price),
            stock=product_data.stock,
            is_active=product_data.is_active,
        )
        return Product.model_validate(db_product)

    async def get_product(self, product_id: uuid.UUID) -> Product:
        """Get product by ID."""
        logger.info("Getting product", product_id=str(product_id))

        db_product = await self.repository.get_by_id(product_id)
        if not db_product:
            raise ProductNotFoundError(f"Product with ID {product_id} not found")

        return Product.model_validate(db_product)

    async def update_product(
        self, product_id: uuid.UUID, product_data: ProductUpdate
    ) -> Product:
        """Update product."""
        logger.info("Updating product", product_id=str(product_id))

        update_data = {}
        if product_data.price is not None:
            update_data["price"] = float(product_data.price)
        if product_data.stock is not None:
            update_data["stock"] = product_data.stock
        if product_data.is_active is not None:
            update_data["is_active"] = product_data.is_active

        if not update_data:
            # No changes, return current product
            return await self.get_product(product_id)

        db_product = await self.repository.update_product(product_id, **update_data)
        return Product.model_validate(db_product)

    async def search_products(
        self,
        q: str | None = None,
        is_active: bool | None = None,
        cursor: str | None = None,
        limit: int = 20,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> ProductList:
        """Search products with cursor-based pagination."""
        logger.info(
            "Searching products",
            query=q,
            is_active=is_active,
            cursor=cursor,
            limit=limit,
        )

        # Fetch one extra to check if there are more
        db_products = await self.repository.search_products(
            query=q,
            is_active=is_active,
            limit=limit,
            cursor=cursor,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        has_more = len(db_products) > limit
        if has_more:
            db_products = db_products[:limit]

        products = [Product.model_validate(p) for p in db_products]

        # Generate next cursor
        next_cursor = None
        if has_more and products:
            last_product = products[-1]
            cursor_data = {
                "id": str(last_product.id),
                "sort_field": getattr(last_product, sort_by).isoformat()
                if hasattr(getattr(last_product, sort_by), "isoformat")
                else str(getattr(last_product, sort_by)),
            }
            next_cursor = base64.b64encode(
                safe_json_dumps(cursor_data).encode()
            ).decode()

        return ProductList(items=products, cursor=next_cursor, has_more=has_more)

    async def reserve_stock(self, product_id: uuid.UUID, quantity: int) -> bool:
        """Reserve stock for product."""
        logger.info("Reserving stock", product_id=str(product_id), quantity=quantity)

        success = await self.repository.reserve_stock(product_id, quantity)
        if not success:
            product = await self.repository.get_by_id(product_id)
            if not product:
                raise ProductNotFoundError(f"Product with ID {product_id} not found")
            if product.stock < quantity:
                raise InsufficientStockError(
                    f"Insufficient stock. Available: {product.stock}, Requested: {quantity}"
                )
            if not product.is_active:
                raise ProductNotFoundError(
                    f"Product with ID {product_id} is not active"
                )

        return success

    async def release_stock(self, product_id: uuid.UUID, quantity: int) -> bool:
        """Release reserved stock."""
        logger.info("Releasing stock", product_id=str(product_id), quantity=quantity)
        return await self.repository.release_stock(product_id, quantity)

    async def get_products_by_ids(self, product_ids: list[uuid.UUID]) -> list[Product]:
        """Get multiple products by IDs."""
        logger.info(
            "Getting products by IDs", product_ids=[str(pid) for pid in product_ids]
        )

        products = []
        for product_id in product_ids:
            db_product = await self.repository.get_by_id(product_id)
            if db_product:
                products.append(Product.model_validate(db_product))

        return products
