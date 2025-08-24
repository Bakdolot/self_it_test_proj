

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ProductNotFoundError
from app.core.logging import get_logger
from app.db.database import get_db
from app.schemas.common import ErrorResponse
from app.schemas.products import Product, ProductCreate, ProductUpdate
from app.services.products import ProductService

logger = get_logger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


async def verify_admin_key(
    x_admin_key: Annotated[str, Header(alias="X-Admin-Key")]
) -> None:
    """Verify admin API key."""
    if x_admin_key != settings.admin_secret:
        logger.warning("Invalid admin key provided", provided_key=x_admin_key[:10] + "...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid admin key"
        )


@router.post(
    "/products",
    response_model=Product,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        409: {"model": ErrorResponse, "description": "Product name already exists"}
    }
)
async def create_product(
    product_data: ProductCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[None, Depends(verify_admin_key)]
) -> Product:
    """Create a new product."""
    logger.info("Admin creating product", name=product_data.name)

    try:
        service = ProductService(session)
        product = await service.create_product(product_data)
        await session.commit()

        logger.info("Product created successfully", product_id=str(product.id))
        return product

    except ValueError as e:
        logger.error("Product creation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Unexpected error creating product", error=str(e))
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.patch(
    "/products/{product_id}",
    response_model=Product,
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Product not found"}
    }
)
async def update_product(
    product_id: uuid.UUID,
    product_data: ProductUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[None, Depends(verify_admin_key)]
) -> Product:
    """Update a product."""
    logger.info("Admin updating product", product_id=str(product_id))

    try:
        service = ProductService(session)
        product = await service.update_product(product_id, product_data)
        await session.commit()

        logger.info("Product updated successfully", product_id=str(product.id))
        return product

    except ProductNotFoundError as e:
        logger.error("Product not found for update", product_id=str(product_id))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Unexpected error updating product", error=str(e))
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )
