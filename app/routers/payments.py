

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidWebhookSignatureError, OrderNotFoundError
from app.core.logging import get_logger
from app.db.database import get_db
from app.schemas.common import ErrorResponse, SuccessResponse
from app.schemas.payments import PaymentRequest, PaymentResponse, PaymentWebhook
from app.services.orders import OrderService
from app.services.payments import payment_service

logger = get_logger(__name__)
router = APIRouter(prefix="/payments", tags=["payments"])


@router.post(
    "/callback",
    response_model=SuccessResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid signature or payload"},
        404: {"model": ErrorResponse, "description": "Order not found"}
    }
)
async def payment_webhook(
    webhook_data: PaymentWebhook,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db)],
    x_signature: Annotated[str, Header(alias="X-Signature")]
) -> SuccessResponse:
    """Handle payment webhook from payment provider."""
    logger.info(
        "Received payment webhook",
        payment_id=webhook_data.payment_id,
        status=webhook_data.status,
        order_id=str(webhook_data.order_id) if webhook_data.order_id else None
    )

    try:
        # Get raw request body for signature verification
        body = await request.body()
        payload = body.decode()

        # Verify webhook signature
        payment_service.validate_webhook_signature(payload, x_signature)

        # Process payment result
        if webhook_data.order_id:
            order_service = OrderService(session)
            success = webhook_data.status.value == "success"

            await order_service.update_order_payment(
                webhook_data.order_id,
                webhook_data.payment_id,
                success
            )

            logger.info(
                "Payment webhook processed successfully",
                payment_id=webhook_data.payment_id,
                order_id=str(webhook_data.order_id),
                success=success
            )

        return SuccessResponse(message="Webhook processed successfully")

    except InvalidWebhookSignatureError as e:
        logger.error("Invalid webhook signature", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except OrderNotFoundError as e:
        logger.error("Order not found in webhook", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Error processing payment webhook", error=str(e))
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.post(
    "/_fake_payments",
    response_model=PaymentResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid payment request"}
    }
)
async def fake_payment_endpoint(
    payment_request: PaymentRequest
) -> PaymentResponse:
    """
    Fake payment endpoint that simulates external payment provider.
    This endpoint would normally be provided by the external payment service.
    """
    logger.info(
        "Fake payment endpoint called",
        order_id=str(payment_request.order_id),
        amount=str(payment_request.amount)
    )

    try:
        result = await payment_service.process_payment(payment_request)

        logger.info(
            "Fake payment created",
            payment_id=result.payment_id,
            order_id=str(payment_request.order_id)
        )

        return result

    except Exception as e:
        logger.error("Error in fake payment endpoint", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )
