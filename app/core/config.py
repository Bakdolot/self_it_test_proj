"""Configuration module using Pydantic settings."""

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://user:password@localhost:5432/orders_db",
        description="PostgreSQL database URL",
    )

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL for caching and rate limiting",
    )

    # API
    admin_secret: str = Field(
        default="super-secret-admin-key", description="Admin API secret key"
    )

    # Payment webhook
    payment_webhook_secret: str = Field(
        default="payment-webhook-secret",
        description="HMAC secret for payment webhook verification",
    )

    # Rate limiting
    rate_limit_requests: int = Field(default=5, description="Requests per minute")
    rate_limit_window: int = Field(
        default=60, description="Rate limit window in seconds"
    )

    # Outbox worker
    outbox_retry_attempts: int = Field(
        default=5, description="Max retry attempts for outbox"
    )
    outbox_initial_delay: float = Field(
        default=1.0, description="Initial retry delay in seconds"
    )

    # Logging
    log_level: str = Field(default="INFO", description="Logging level")

    # Environment
    environment: str = Field(default="development", description="Environment name")

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()
