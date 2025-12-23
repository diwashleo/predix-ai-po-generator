"""
Sync API endpoints.
Handles manual Shopify data synchronization.

The actual sync is done by Dev 3 (Shopify integration).
We just provide the API endpoints to trigger/check sync.
"""

from fastapi import APIRouter, HTTPException
from app.models.sync import SyncTrigger, SyncResponse, SyncStatus
from app.models.common import ErrorResponse

# Create router
router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("", response_model=SyncResponse, status_code=202)
async def trigger_sync(
    trigger: SyncTrigger
):
    """
    Trigger manual data sync from Shopify.
    
    This endpoint:
    1. Validates the store exists
    2. Triggers Dev 3's sync job ASYNCHRONOUSLY
    3. Returns immediately with sync_id
    4. User can check progress with /sync/status/{sync_id}
    
    Request body:
    - store_id: UUID of store to sync
    
    Returns:
    - sync_id: Unique ID for this sync operation
    - message: Confirmation message
    - estimated_duration: How long sync typically takes
    
    Errors:
    - 404: Store not found
    - 409: Sync already in progress for this store
    
    Note: This returns 202 Accepted (not 200) because sync is async.
    
    Example:
```json
    POST /api/v1/sync
    {
        "store_id": "789e0123-e89b-12d3-a456-426614174002"
    }
```
    
    Response:
```json
    {
        "sync_id": "sync_abc123def456",
        "message": "Sync started",
        "estimated_duration": "2-5 minutes"
    }
```
    """
    
    # TODO: Implement after Dev 3 creates sync job
    # 
    # Step 1: Check if store exists
    # store = await db_get_store_by_id(trigger.store_id)
    # if not store:
    #     raise HTTPException(status_code=404, detail="Store not found")
    # 
    # Step 2: Check if sync already running
    # if await sync_in_progress(trigger.store_id):
    #     raise HTTPException(
    #         status_code=409, 
    #         detail="Sync already in progress for this store"
    #     )
    # 
    # Step 3: Trigger Dev 3's sync job (ASYNC)
    # sync_id = await trigger_shopify_sync(trigger.store_id)
    # 
    # return SyncResponse(
    #     sync_id=sync_id,
    #     message="Sync started",
    #     estimated_duration="2-5 minutes"
    # )
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's sync implementation"
    )


@router.get("/status/{sync_id}", response_model=SyncStatus)
async def get_sync_status(
    sync_id: str
):
    """
    Check the status of a sync operation.
    
    Path parameters:
    - sync_id: The ID returned from POST /sync
    
    Returns:
    - sync_id: The sync operation ID
    - status: "in_progress" | "completed" | "failed"
    - progress: Percentage complete (0-100)
    - message: Current step or error message
    - error: Error details if status is "failed"
    
    Errors:
    - 404: Sync ID not found
    
    Example:
```
    GET /api/v1/sync/status/sync_abc123def456
```
    
    Response (in progress):
```json
    {
        "sync_id": "sync_abc123def456",
        "status": "in_progress",
        "progress": 65,
        "message": "Fetching orders from Shopify...",
        "error": null
    }
```
    
    Response (completed):
```json
    {
        "sync_id": "sync_abc123def456",
        "status": "completed",
        "progress": 100,
        "message": "Sync completed successfully",
        "error": null
    }
```
    """
    
    # TODO: Implement after Dev 3 creates sync status tracking
    # 
    # status = await get_sync_status_from_db(sync_id)
    # if not status:
    #     raise HTTPException(status_code=404, detail="Sync ID not found")
    # 
    # return status
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's sync implementation"
    )