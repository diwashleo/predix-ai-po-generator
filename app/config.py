"""
app/config.py
Application configuration using Pydantic BaseSettings.
Loads settings from environment variables and .env file.
"""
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
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Environment
    ENVIRONMENT: str = "development"

    # Shopify OAuth
    SHOPIFY_API_KEY: str
    SHOPIFY_API_SECRET: str
    SHOPIFY_REDIRECT_URI: str
    SHOPIFY_SCOPES: str = "read_products,read_inventory,read_orders,read_locations"

    # Google OAuth
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: str
    GOOGLE_REDIRECT_URI: str
    
    # Risk thresholds (configurable)
    RISK_THRESHOLD_HIGH: int = 7  # days
    RISK_THRESHOLD_MEDIUM: int = 14  # days

    # Reorder defaults
    DEFAULT_COVERAGE_DAYS: int = 30
    DEFAULT_SAFETY_MULTIPLIER_LOW: float = 1.0
    DEFAULT_SAFETY_MULTIPLIER_HIGH: float = 1.5

    # Reorder calculation
    DEFAULT_SERVICE_LEVEL: float = 0.95  # 95% confidence (recommended)
    # Service level options: 0.85, 0.90, 0.95, 0.98, 0.99
    # Higher = more safety stock, lower = accept more stockout risk

    # Safety stock days based on volatility
    SAFETY_DAYS_STABLE: int = 5      # volatility < 0.3
    SAFETY_DAYS_MODERATE: int = 7    # volatility 0.3-0.5
    SAFETY_DAYS_VOLATILE: int = 10   # volatility > 0.5

    # Volatility thresholds
    VOLATILITY_THRESHOLD_LOW: float = 0.3   # Below this = stable
    VOLATILITY_THRESHOLD_HIGH: float = 0.5  # Above this = volatile

    # Low confidence detection thresholds
    LOW_CONFIDENCE_MIN_SALES: float = 0.5        # Minimum daily sales
    LOW_CONFIDENCE_MIN_DAYS: int = 14            # Minimum data days
    LOW_CONFIDENCE_MAX_VOLATILITY: float = 0.8   # Maximum acceptable volatility

    # Safety stock bounds (in days)
    SAFETY_STOCK_MIN_DAYS: int = 3
    SAFETY_STOCK_MAX_DAYS: int = 21

    # Reorder quantity rounding thresholds
    ROUND_THRESHOLD_SMALL: int = 20    # Below this: round to nearest 1
    ROUND_THRESHOLD_MEDIUM: int = 100  # Below this: round to nearest 5
    # Above ROUND_THRESHOLD_MEDIUM: round to nearest 10

    # Draft expiration
    DRAFT_EXPIRATION_DAYS: int = 7  # Auto-delete drafts after 7 days

    # Enable/disable rate limiting
    RATE_LIMIT_ENABLED: bool
    
    # Specific endpoint limits
    RATE_LIMIT_AUTH: str
    RATE_LIMIT_CHAT: str
    RATE_LIMIT_SYNC: str
    RATE_LIMIT_PRODUCTS: str
    RATE_LIMIT_DRAFTS: str

    # Resend Email Settings
    RESEND_API_KEY: str
    MAIL_FROM: str
    MAIL_FROM_NAME: str
    
    # Frontend URL
    FRONTEND_URL: str

    BACKEND_URL: str

    model_config: ConfigDict = ConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()

