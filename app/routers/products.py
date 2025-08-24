from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.database import get_db
from app.schemas.common import ErrorResponse
from app.schemas.products import ProductList
from app.services.products import ProductService

logger = get_logger(__name__)
router = APIRouter(prefix="/products", tags=["products"])


@router.get(
    "/",
    response_model=ProductList,
    responses={400: {"model": ErrorResponse, "description": "Invalid parameters"}},
)
async def list_products(
    session: Annotated[AsyncSession, Depends(get_db)],
    q: Annotated[str | None, Query(description="Search query")] = None,
    is_active: Annotated[
        bool | None, Query(description="Filter by active status")
    ] = None,
    cursor: Annotated[str | None, Query(description="Pagination cursor")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    sort_by: Annotated[str, Query(description="Sort field")] = "created_at",
    sort_order: Annotated[
        str, Query(pattern="^(asc|desc)$", description="Sort order")
    ] = "desc",
) -> ProductList:
    """List products with filtering and cursor-based pagination."""
    logger.info(
        "Listing products",
        query=q,
        is_active=is_active,
        cursor=cursor,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    try:
        service = ProductService(session)
        products = await service.search_products(
            q=q,
            is_active=is_active,
            cursor=cursor,
            limit=limit,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        logger.info("Products listed successfully", count=len(products.items))
        return products

    except Exception as e:
        logger.error("Error listing products", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )
