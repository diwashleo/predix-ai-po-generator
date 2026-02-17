"""
app/models/sync.py
Sync-related Pydantic models.
Define the structure of sync requests/responses.
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class SyncTrigger(BaseModel):
    """
    Request body for triggering sync.
    """
    store_id: str = Field(description="Store UUID to sync")
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "store_id": "789e0123-e89b-12d3-a456-426614174002"
            }
        }
    )


class SyncResponse(BaseModel):
    """
    Response when sync is triggered.
    """
    sync_id: str = Field(description="Unique sync operation ID")
    message: str = Field(description="Status message")
    estimated_duration: str = Field(
        description="Estimated completion time"
    )
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "sync_id": "sync_abc123def456",
                "message": "Sync started",
                "estimated_duration": "2-5 minutes"
            }
        }
    )


class SyncStatus(BaseModel):
    """
    Response for sync status check.
    """
    sync_id: str = Field(description="Sync operation ID")
    status: Literal["in_progress", "completed", "failed"] = Field(
        description="Current sync status"
    )
    progress: int = Field(
        ge=0,
        le=100,
        description="Progress percentage (0-100)"
    )
    message: str = Field(description="Current step description")
    error: str | None = Field(
        None,
        description="Error message if status is 'failed'"
    )
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "sync_id": "sync_abc123def456",
                "status": "in_progress",
                "progress": 65,
                "message": "Fetching orders from Shopify...",
                "error": None
            }
        }
    )