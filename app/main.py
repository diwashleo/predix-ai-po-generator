from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from contextlib import asynccontextmanager
from app.api.v1 import products, drafts, chat, sync, auth, shopify_test, vendors
from app.services.scheduler.sync_scheduler import scheduler 

@asynccontextmanager
async def lifespan(app: FastAPI):
    # -----------------------------
    # Startup: Runs when the app starts
    # -----------------------------
    print("🚀 Predix API starting up...")
    print(f"📝 Environment: {settings.ENVIRONMENT}")
    print(f"🤖 AI Model: {settings.GROQ_MODEL}")

    # Future additions can go here:
    # - Start background scheduler (e.g., APScheduler)
    # - Warm up AI models
    # - Connect to external services
    # - Load caches, etc.

    # Start background scheduler
    scheduler.start()

    yield  # ← App runs normally from here

    # -----------------------------
    # Shutdown: Runs when the app stops
    # -----------------------------
    print("👋 Predix API shutting down...")

    # Stop background scheduler
    scheduler.stop()

    # Future cleanup can go here:
    # - Stop background tasks
    # - Close connections
    # - Save state if needed

app = FastAPI(
    title="Predix API",
    description="AI-powered PO Generator for Shopify Brands",
    version="1.0.0",
    docs_url="/docs",  # Swagger UI at /docs
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", # Frontend URL
        "http://localhost:3001", # Alternative port
        # Dev 3 will add production URLs later
    ],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(products.router, prefix="/api/v1")
app.include_router(drafts.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(sync.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(shopify_test.router, prefix="/api/v1")
app.include_router(vendors.router, prefix="/api/v1")


@app.get("/")
async def root():
    """
    Root endpoint - health check.
    """
    return {
        "message": "Predix API is running",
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

# Run with: uvicorn app.main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True  # Auto-reload on code changes
    )