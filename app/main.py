"""
app/main.py
Main application entry point for the PREDIX API.
Sets up FastAPI app, middleware, routes, and background tasks.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api.v1 import products, chat, sync, auth, shopify_test, vendors, vendor_drafts, purchase_orders, auth_user, auth_google, webhooks, billing, public, dashboard

from app.api.v1.admin import auth as admin_auth
from app.api.v1.admin import users as admin_users
from app.api.v1.admin import stores as admin_stores
from app.api.v1.admin import analytics as admin_analytics
from app.api.v1.admin import auth as admin_auth
from app.api.v1.admin import stores as admin_stores
from app.api.v1.admin import system as admin_system
from app.api.v1.admin import users as admin_users
from app.config import settings
from app.services.rate_limiter import limiter, rate_limit_exceeded_handler
from app.services.scheduler.sync_scheduler import scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    # -----------------------------
    # Startup: Runs when the app starts
    # -----------------------------
    print("🚀 Stockout Guard API starting up...")
    print(f"📝 Environment: {settings.ENVIRONMENT}")
    print(f"🤖 AI Provider: {settings.AI_PROVIDER}")
    print(
        f"🤖 AI Model: {settings.GROQ_MODEL if settings.AI_PROVIDER == 'groq' else settings.ANTHROPIC_MODEL}"
    )
    print(
        f"🚦 Rate Limiting: {'Enabled' if settings.RATE_LIMIT_ENABLED else 'Disabled'}"
    )

    # Start background scheduler
    scheduler.start()

    yield  # ← App runs normally from here

    # -----------------------------
    # Shutdown: Runs when the app stops
    # -----------------------------
    print("👋 PREDIX API shutting down...")

    # Stop background scheduler
    scheduler.stop()


app = FastAPI(
    title="PREDIX API",
    description="AI-powered PO Generator Tool for Shopify D2C Brands",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ADD RATE LIMITER TO APP STATE
app.state.limiter = limiter

# ADD RATE LIMIT EXCEPTION HANDLER
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        settings.FRONTEND_URL
    ],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Exception Handlers
@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """Handle ValueError exceptions (bad input)."""
    return JSONResponse(
        status_code=400, content={"detail": str(exc), "error_code": "INVALID_INPUT"}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other unhandled exceptions."""
    print(f"❌ Unhandled exception: {exc}")
    import traceback

    traceback.print_exc()

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error_code": "INTERNAL_ERROR"},
    )


# Include API routers
app.include_router(auth_user.router, prefix="/api/v1")
app.include_router(auth_google.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(products.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(sync.router, prefix="/api/v1")
app.include_router(shopify_test.router, prefix="/api/v1")
app.include_router(vendors.router, prefix="/api/v1")
app.include_router(vendor_drafts.router, prefix="/api/v1")
app.include_router(purchase_orders.router, prefix="/api/v1")
app.include_router(webhooks.router, prefix="/api/v1")
app.include_router(billing.router, prefix="/api/v1")
app.include_router(public.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(admin_auth.router, prefix="/api/v1/admin", tags=["admin-auth"])
app.include_router(admin_users.router, prefix="/api/v1/admin", tags=["admin-users"])
app.include_router(admin_stores.router, prefix="/api/v1/admin", tags=["admin-stores"])
app.include_router(
    admin_analytics.router, prefix="/api/v1/admin", tags=["admin-analytics"]
)
app.include_router(admin_system.router, prefix="/api/v1/admin", tags=["admin-system"])


@app.get("/")
async def root():
    """
    Root endpoint - health check.
    """
    return {
        "message": "Stockout Guard API is running",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
        "ai_provider": settings.AI_PROVIDER,
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint for monitoring.
    """
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "ai_provider": settings.AI_PROVIDER,
    }


@app.get("/debug/routes")
async def list_routes():
    """Debug endpoint to see all registered routes."""
    routes = []
    for route in app.routes:
        if hasattr(route, "path"):
            routes.append(
                {
                    "path": route.path,
                    "name": route.name if hasattr(route, "name") else None,
                    "methods": list(route.methods) if hasattr(route, "methods") else [],
                }
            )
    return {"routes": routes}


# Run with: uvicorn app.main:app --reload
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

