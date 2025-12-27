from typing import Literal

from pydantic import ConfigDict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str

    # Redis
    REDIS_URL: str

    # GROQ AI (for development)
    GROQ_API_KEY: str
    GROQ_MODEL: str

    # AI Provider selection
    AI_PROVIDER: Literal["groq", "anthropic"] = "groq"

    # Anthropic AI (for production)
    ANTHROPIC_API_KEY: str
    ANTHROPIC_MODEL: str

    # Security
    JWT_SECRET_KEY: str
    ENCRYPTION_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_DAYS: int = 7

    # Environment
    ENVIRONMENT: str = "development"

    # Shopify OAuth
    SHOPIFY_API_KEY: str
    SHOPIFY_API_SECRET: str
    SHOPIFY_REDIRECT_URI: str
    SHOPIFY_SCOPES: str = "read_products,read_inventory,read_orders,read_locations"
    
    # Risk thresholds (configurable)
    RISK_THRESHOLD_HIGH: int = 7  # days
    RISK_THRESHOLD_MEDIUM: int = 14  # days

    # Reorder defaults
    DEFAULT_COVERAGE_DAYS: int = 30
    DEFAULT_SAFETY_MULTIPLIER_LOW: float = 1.0
    DEFAULT_SAFETY_MULTIPLIER_HIGH: float = 1.5

    model_config: ConfigDict = ConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()

