from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings

app = FastAPI(
    title="Predix API",
    description="AI-powered PO Generator for Shopify Brands",
    version="1.0.0",
    docs_url="/docs",  # Swagger UI at /docs
    redoc_url="/redoc"  # ReDoc at /redoc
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

@app.get("/")
async def root():
    """
    Root endpoint - health check.
    """
    return {
        "message": "PREDIX API is running",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT
    }

@app.get("/health")
async def health_check():
    """
    Health check endpoint for monitoring.
    """
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT
    }


# Startup event
@app.on_event("startup")
async def startup_event():
    """
    Run when application starts.
    Will add background job scheduler here later.
    """
    print("🚀 Predix API starting up...")
    print(f"📝 Environment: {settings.ENVIRONMENT}")
    print(f"🤖 AI Model: {settings.GROQ_MODEL}")


# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """
    Run when application shuts down.
    Will add cleanup code here later.
    """
    print("👋 Predix API shutting down...")

# Run with: uvicorn app.main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True  # Auto-reload on code changes
    )