"""
app/api/v1/admin/__init__.py
Admin API router.
Aggregates all admin endpoints.
"""

from fastapi import APIRouter
from app.api.v1.admin import (
    auth,
    users,
    stores,
    analytics,
    system
)

router = APIRouter(prefix="/admin", tags=["admin"])

# Mount sub-routers
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(stores.router)
router.include_router(analytics.router)
router.include_router(system.router)