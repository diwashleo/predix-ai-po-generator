"""
app/models/__init__.py
Pydantic models for API request/response validation.
"""

from app.models.common import ErrorResponse, SuccessResponse
from app.models.product import (
    ProductResponse,
    ProductDetail,
    ProductListResponse,
    SalesData,
    AIClassification
)
from app.models.draft import (
    DraftCreate,
    DraftUpdate,
    DraftResponse,
    AIReasoning
)
from app.models.chat import ChatRequest, ChatResponse
from app.models.sync import SyncTrigger, SyncResponse, SyncStatus

__all__ = [
    # Common
    "ErrorResponse",
    "SuccessResponse",
    # Product
    "ProductResponse",
    "ProductDetail",
    "ProductListResponse",
    "SalesData",
    "AIClassification",
    # Draft
    "DraftCreate",
    "DraftUpdate",
    "DraftResponse",
    "AIReasoning",
    # Chat
    "ChatRequest",
    "ChatResponse",
    # Sync
    "SyncTrigger",
    "SyncResponse",
    "SyncStatus",
]