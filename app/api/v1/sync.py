"""
Sync API endpoints.
Placeholder for Shopify sync (implemented by Dev 3).
"""

from fastapi import APIRouter, HTTPException
from app.models.sync import SyncTrigger, SyncResponse, SyncStatus

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("", response_model=SyncResponse, status_code=202)
async def trigger_sync(trigger: SyncTrigger):
    """Trigger manual Shopify sync (not implemented yet)"""
    raise HTTPException(
        status_code=501,
        detail="Sync not implemented yet - waiting for Dev 3's Shopify integration"
    )


@router.get("/status/{sync_id}", response_model=SyncStatus)
async def get_sync_status(sync_id: str):
    """Check sync status (not implemented yet)"""
    raise HTTPException(
        status_code=501,
        detail="Sync not implemented yet - waiting for Dev 3's Shopify integration"
    )