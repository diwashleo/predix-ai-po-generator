"""
Drafts API endpoints.
Handles reorder draft creation, updates, and retrieval.

This is where we use YOUR Reorder Engine!
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List
from app.models.draft import DraftCreate, DraftUpdate, DraftResponse
from app.models.common import ErrorResponse, SuccessResponse
from app.services.calculation.reorder import ReorderEngine
from app.services.ai.client import AIClient

# Create router
router = APIRouter(prefix="/drafts", tags=["drafts"])


@router.post("", response_model=DraftResponse, status_code=201)
async def create_draft(
    draft_data: DraftCreate
):
    """
    Generate AI-powered reorder draft.
    
    This endpoint:
    1. Fetches product data (from Dev 3's database)
    2. Runs YOUR ReorderEngine to calculate smart quantity
    3. Saves draft to database (via Dev 3)
    4. Returns draft with full reasoning
    
    Request body:
    - product_id: UUID of product to reorder
    - coverage_days: Target days of stock (default: 30)
    
    Returns:
    - Draft with suggested quantity
    - Complete AI reasoning breakdown
    - Confidence level
    
    Errors:
    - 404: Product not found
    - 422: Invalid coverage days
    
    Example:
```json
    POST /api/v1/drafts
    {
        "product_id": "123e4567-e89b-12d3-a456-426614174000",
        "coverage_days": 30
    }
```
    """
    
    # TODO: Implement after Dev 3 provides database functions
    # 
    # Step 1: Get product from database
    # product = await db_get_product_by_id(draft_data.product_id)
    # if not product:
    #     raise HTTPException(status_code=404, detail="Product not found")
    # 
    # Step 2: Get store location
    # store = await db_get_store_by_id(product.store_id)
    # store_location = store.store_location or {"hemisphere": "Northern"}
    # 
    # Step 3: Prepare product data for ReorderEngine
    # product_data = {
    #     "current_stock": product.current_stock,
    #     "sales_data": product.sales_data,
    #     "ai_classification": product.ai_classification,
    #     "title": product.title
    # }
    # 
    # Step 4: Run YOUR ReorderEngine
    # ai_client = AIClient()
    # engine = ReorderEngine(
    #     product_data=product_data,
    #     store_location=store_location,
    #     ai_client=ai_client
    # )
    # 
    # result = await engine.calculate_reorder_quantity(
    #     coverage_days=draft_data.coverage_days or 30
    # )
    # 
    # Step 5: Save draft to database
    # draft = await db_create_draft(
    #     store_id=product.store_id,
    #     product_id=product.id,
    #     suggested_qty=result['suggested_qty'],
    #     coverage_days=draft_data.coverage_days or 30,
    #     ai_reasoning=result['reasoning']
    # )
    # 
    # return draft
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database functions"
    )


@router.put("/{draft_id}", response_model=DraftResponse)
async def update_draft(
    draft_id: str,
    updates: DraftUpdate
):
    """
    Update draft with user edits.
    
    Users can edit:
    - Quantity (override AI suggestion)
    - Lead time (vendor delivery time)
    - MOQ (minimum order quantity)
    - Notes (user comments)
    
    If lead time or MOQ is provided for the first time,
    Dev 3 will "learn" it for the vendor.
    
    Path parameters:
    - draft_id: UUID of the draft
    
    Request body:
    - user_edited_qty: User's quantity (optional)
    - lead_time_days: Vendor lead time (optional)
    - moq: Minimum order quantity (optional)
    - user_notes: User's notes (optional)
    
    Returns:
    - Updated draft
    
    Errors:
    - 404: Draft not found
    - 422: Invalid values
    
    Example:
```json
    PUT /api/v1/drafts/456e7890-e89b-12d3-a456-426614174001
    {
        "user_edited_qty": 200,
        "lead_time_days": 14,
        "moq": 50,
        "user_notes": "Adjusted for upcoming sale"
    }
```
    """
    
    # TODO: Implement after Dev 3 provides database functions
    # 
    # Step 1: Get draft from database
    # draft = await db_get_draft_by_id(draft_id)
    # if not draft:
    #     raise HTTPException(status_code=404, detail="Draft not found")
    # 
    # Step 2: Update draft fields
    # if updates.user_edited_qty is not None:
    #     draft.user_edited_qty = updates.user_edited_qty
    # if updates.lead_time_days is not None:
    #     draft.lead_time_days = updates.lead_time_days
    # if updates.moq is not None:
    #     draft.moq = updates.moq
    # if updates.user_notes is not None:
    #     draft.user_notes = updates.user_notes
    # 
    # Step 3: Save to database
    # updated_draft = await db_update_draft(draft)
    # 
    # Step 4: If vendor info provided, update vendor table (Dev 3 handles)
    # if updates.lead_time_days or updates.moq:
    #     await db_update_vendor_info(draft.vendor_id, updates)
    # 
    # return updated_draft
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database functions"
    )


@router.get("/{draft_id}", response_model=DraftResponse)
async def get_draft(
    draft_id: str
):
    """
    Get a single draft by ID.
    
    Path parameters:
    - draft_id: UUID of the draft
    
    Returns:
    - Draft with full details and reasoning
    
    Errors:
    - 404: Draft not found
    
    Example:
```
    GET /api/v1/drafts/456e7890-e89b-12d3-a456-426614174001
```
    """
    
    # TODO: Implement after Dev 3 provides database functions
    # draft = await db_get_draft_by_id(draft_id)
    # if not draft:
    #     raise HTTPException(status_code=404, detail="Draft not found")
    # return draft
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database functions"
    )


@router.delete("/{draft_id}", response_model=SuccessResponse)
async def delete_draft(
    draft_id: str
):
    """
    Delete (discard) a draft.
    
    Path parameters:
    - draft_id: UUID of the draft
    
    Returns:
    - Success message
    
    Errors:
    - 404: Draft not found
    
    Example:
```
    DELETE /api/v1/drafts/456e7890-e89b-12d3-a456-426614174001
```
    """
    
    # TODO: Implement after Dev 3 provides database functions
    # draft = await db_get_draft_by_id(draft_id)
    # if not draft:
    #     raise HTTPException(status_code=404, detail="Draft not found")
    # 
    # await db_delete_draft(draft_id)
    # return SuccessResponse(message="Draft deleted successfully")
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database functions"
    )