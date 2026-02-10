from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from contextlib import asynccontextmanager
from app.services.scheduler.sync_scheduler import scheduler
from app.services.rate_limiter import limiter, rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.v1 import products, chat, sync, auth, shopify_test, vendors, vendor_drafts, purchase_orders, auth_user, auth_google

@asynccontextmanager
async def lifespan(app: FastAPI):
    # -----------------------------
    # Startup: Runs when the app starts
    # -----------------------------
    print("🚀 Stockout Guard API starting up...")
    print(f"📝 Environment: {settings.ENVIRONMENT}")
    print(f"🤖 AI Provider: {settings.AI_PROVIDER}")
    print(f"🤖 AI Model: {settings.GROQ_MODEL if settings.AI_PROVIDER == 'groq' else settings.ANTHROPIC_MODEL}")
    print(f"🚦 Rate Limiting: {'Enabled' if settings.RATE_LIMIT_ENABLED else 'Disabled'}")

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
    lifespan=lifespan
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
        "http://localhost:3001",
        "http://localhost:5173",
        "http://192.168.18.100:3000"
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
        status_code=400,
        content={
            "detail": str(exc),
            "error_code": "INVALID_INPUT"
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other unhandled exceptions."""
    print(f"❌ Unhandled exception: {exc}")
    import traceback
    traceback.print_exc()
    
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "error_code": "INTERNAL_ERROR"
        }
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

@app.get("/")
async def root():
    """
    Root endpoint - health check.
    """
    return {
        "message": "Stockout Guard API is running",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
        "ai_provider": settings.AI_PROVIDER
    }

@app.get("/health")
async def health_check():
    """
    Health check endpoint for monitoring.
    """
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "ai_provider": settings.AI_PROVIDER
    }

@app.get("/debug/routes")
async def list_routes():
    """Debug endpoint to see all registered routes."""
    routes = []
    for route in app.routes:
        if hasattr(route, "path"):
            routes.append({
                "path": route.path,
                "name": route.name if hasattr(route, "name") else None,
                "methods": list(route.methods) if hasattr(route, "methods") else []
            })
    return {"routes": routes}

# Run with: uvicorn app.main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
    