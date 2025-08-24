

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    IdempotencyKeyConflictError,
    InsufficientStockError,
    InvalidOrderStatusError,
    OrderNotFoundError,
    ProductNotFoundError,
    RateLimitExceededError,
)
from app.core.logging import get_logger, log_context
from app.db.database import get_db
from app.schemas.common import ErrorResponse
from app.schemas.orders import Order, OrderCancel, OrderCreate
from app.services.orders import OrderService
from app.services.rate_limiting import rate_limit_service

logger = get_logger(__name__)
router = APIRouter(prefix="/orders", tags=["orders"])


async def get_client_identifier(request: Request) -> str:
    """Get client identifier for rate limiting (IP or user email)."""
    # Try to get user email from request body if it's a POST request
    if request.method == "POST":
        try:
            body = await request.json()
            if "user_email" in body:
                return f"user:{body['user_email']}"
        except Exception:
            pass

    # Fall back to IP address
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return f"ip:{forwarded_for.split(',')[0].strip()}"

    client_host = request.client.host if request.client else "unknown"
    return f"ip:{client_host}"


@router.post(
    "/",
    response_model=Order,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        409: {"model": ErrorResponse, "description": "Conflict (insufficient stock or idempotency)"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"}
    }
)
async def create_order(
    order_data: OrderCreate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")]
) -> Order:
    """Create a new order with idempotency support."""
    client_id = await get_client_identifier(request)

    with log_context():
        logger.info(
            "Creating order",
            user_email=order_data.user_email,
            items_count=len(order_data.items),
            idempotency_key=idempotency_key,
            client_id=client_id
        )

        try:
            # Check rate limit
            await rate_limit_service.enforce_rate_limit(client_id)

            # Create order
            service = OrderService(session)
            order = await service.create_order(order_data, idempotency_key)

            logger.info("Order created successfully", order_id=str(order.id))
            return order

        except RateLimitExceededError as e:
            logger.warning("Rate limit exceeded", client_id=client_id)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(e)
            )
        except IdempotencyKeyConflictError as e:
            logger.error("Idempotency key conflict", idempotency_key=idempotency_key)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(e)
            )
        except (ProductNotFoundError, InsufficientStockError) as e:
            logger.error("Order creation failed", error=str(e))
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(e)
            )
        except Exception as e:
            logger.error("Unexpected error creating order", error=str(e))
            await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal server error"
            )


@router.get(
    "/{order_id}",
    response_model=Order,
    responses={
        404: {"model": ErrorResponse, "description": "Order not found"}
    }
)
async def get_order(
    order_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)]
) -> Order:
    """Get order by ID."""
    logger.info("Getting order", order_id=str(order_id))

    try:
        service = OrderService(session)
        order = await service.get_order(order_id)

        logger.info("Order retrieved successfully", order_id=str(order.id))
        return order

    except OrderNotFoundError as e:
        logger.error("Order not found", order_id=str(order_id))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Unexpected error getting order", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.post(
    "/{order_id}/cancel",
    response_model=Order,
    responses={
        404: {"model": ErrorResponse, "description": "Order not found"},
        409: {"model": ErrorResponse, "description": "Cannot cancel order in current status"}
    }
)
async def cancel_order(
    order_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
    cancel_data: OrderCancel | None = None
) -> Order:
    """Cancel an order."""
    logger.info("Canceling order", order_id=str(order_id))

    try:
        service = OrderService(session)
        order = await service.cancel_order(order_id, cancel_data)

        logger.info("Order canceled successfully", order_id=str(order.id))
        return order

    except OrderNotFoundError as e:
        logger.error("Order not found for cancellation", order_id=str(order_id))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except InvalidOrderStatusError as e:
        logger.error("Cannot cancel order", order_id=str(order_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Unexpected error canceling order", error=str(e))
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )
