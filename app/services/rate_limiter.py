"""
app/services/rate_limiter.py
Rate limiting service using SlowAPI.
Prevents API abuse and protects against DDoS attacks.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from app.config import settings
import redis.asyncio as redis


# Initialize rate limiter
def get_limiter():
    """
    Create and configure rate limiter.
    
    Uses Redis for distributed rate limiting if available,
    otherwise falls back to in-memory storage.
    """
    
    # Try to use Redis for distributed rate limiting
    try:
        # Parse Redis URL
        redis_client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True
        )
        
        print("✅ Rate limiter using Redis storage (distributed)")
        
        limiter = Limiter(
            key_func=get_remote_address,  # Rate limit by IP address
            storage_uri=settings.REDIS_URL,
            enabled=settings.RATE_LIMIT_ENABLED
        )
        
    except Exception as e:
        print(f"⚠️  Redis not available for rate limiting: {e}")
        print("⚠️  Using in-memory storage (won't work with multiple servers)")
        
        limiter = Limiter(
            key_func=get_remote_address,
            enabled=settings.RATE_LIMIT_ENABLED
        )
    
    return limiter


# Create global limiter instance
limiter = get_limiter()


# Custom rate limit exceeded handler
def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> Response:
    """
    Custom error response when rate limit is exceeded.
    
    Returns a user-friendly JSON response with retry information.
    """
    return JSONResponse(
        status_code=429,
        content={
            "error": "Rate limit exceeded",
            "message": f"Too many requests. Please try again later.",
            "detail": str(exc.detail),
            "retry_after": exc.detail.split("Retry after ")[1] if "Retry after" in exc.detail else "60 seconds"
        },
        headers={"Retry-After": "60"}  # Tell client to wait 60 seconds
    )


# Helper function to get current user (for future user-based rate limiting)
def get_user_id(request: Request) -> str:
    """
    Extract user ID from request for user-based rate limiting.
    
    Falls back to IP address if no user is authenticated.
    
    This is a placeholder - implement proper user extraction when you add authentication.
    """
    # TODO: Extract user ID from JWT token when you add authentication
    # For now, use IP address
    return get_remote_address(request)