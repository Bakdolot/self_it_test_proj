
import asyncio
import hashlib
import hmac
import uuid

import httpx

from app.core.config import settings
from app.core.exceptions import InvalidWebhookSignatureError
from app.core.logging import get_logger
from app.schemas.payments import (
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
    PaymentWebhook,
)

logger = get_logger(__name__)


class PaymentService:
    """Service for payment processing (fake implementation)."""

    def __init__(self):
        self.base_url = "http://localhost:8000"  # Same service for fake payments

    async def process_payment(self, payment_request: PaymentRequest) -> PaymentResponse:
        """Process payment through fake payment gateway."""
        logger.info(
            "Processing payment",
            order_id=str(payment_request.order_id),
            amount=str(payment_request.amount)
        )

        # Simulate payment processing
        payment_id = f"pay_{uuid.uuid4().hex[:16]}"

        response = PaymentResponse(
            payment_id=payment_id,
            status=PaymentStatus.SUCCESS,
            order_id=payment_request.order_id,
            amount=payment_request.amount
        )

        logger.info(
            "Payment initiated",
            payment_id=payment_id,
            order_id=str(payment_request.order_id),
        )

        # Simulate async payment processing by scheduling webhook
        # In real implementation, the external payment service would call our webhook
        asyncio.create_task(
            self._simulate_payment_completion(payment_id, payment_request)
        )

        return response

    async def _simulate_payment_completion(
        self,
        payment_id: str,
        payment_request: PaymentRequest,
    ) -> None:
        """Simulate payment completion by calling our own webhook."""
        # Wait a bit to simulate processing time
        await asyncio.sleep(2)

        webhook_data = PaymentWebhook(
            payment_id=payment_id,
            status=PaymentStatus.SUCCESS,
            order_id=payment_request.order_id,
            amount=payment_request.amount,
            failure_reason=None
        )

        # Generate webhook signature
        payload = webhook_data.model_dump_json()
        signature = self._generate_webhook_signature(payload)

        # Call our webhook endpoint
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/payments/callback",
                    headers={
                        "Content-Type": "application/json",
                        "X-Signature": signature
                    },
                    content=payload,
                    timeout=30.0
                )

            logger.info(
                "Webhook sent",
                payment_id=payment_id,
                status=webhook_data.status,
                response_status=response.status_code
            )
        except Exception as e:
            logger.error(
                "Failed to send webhook",
                payment_id=payment_id,
                error=str(e)
            )

    def _generate_webhook_signature(self, payload: str) -> str:
        """Generate HMAC signature for webhook."""
        signature = hmac.new(
            settings.payment_webhook_secret.encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()
        return f"sha256={signature}"

    def verify_webhook_signature(self, payload: str, signature: str) -> bool:
        """Verify webhook signature."""
        expected_signature = self._generate_webhook_signature(payload)

        # Compare signatures safely
        return hmac.compare_digest(signature, expected_signature)

    def validate_webhook_signature(self, payload: str, signature: str) -> None:
        """Validate webhook signature or raise exception."""
        if not signature:
            raise InvalidWebhookSignatureError("Missing webhook signature")

        if not self.verify_webhook_signature(payload, signature):
            logger.error("Invalid webhook signature", signature=signature)
            raise InvalidWebhookSignatureError("Invalid webhook signature")


# Global instance
payment_service = PaymentService()
