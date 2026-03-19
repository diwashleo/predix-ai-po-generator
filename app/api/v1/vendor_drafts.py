"""
app/api/v1/vendor_drafts.py
Vendor Draft API endpoints.
Handles draft listing, detail, editing items, converting to PO, and deletion.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from typing import List, Optional, Dict, Literal
from sqlalchemy.orm import Session
from pydantic import UUID4, BaseModel, Field
from app.db.session import get_db
from app.models.vendor_draft import (
    VendorDraft,
    VendorDraftDetail,
    ConvertToPORequest,
    ConvertToPOResponse
)
from app.services.vendor_draft_service import VendorDraftService
from app.services.rate_limiter import limiter
from app.config import settings
from app.db.models.store import Store
from app.db.models.user import User
from app.db.models.vendor_drafts import VendorDraft as VendorDraftModel
from app.db.models.vendor_draft_items import VendorDraftItem
from app.api.dependencies.auth import get_current_user
from app.services.ai.client import AIClient
import math

router = APIRouter(prefix="/vendor-drafts", tags=["vendor-drafts"])


# ============================================================
# Pydantic models for item editing
# ============================================================

class EditDraftItemRequest(BaseModel):
    """Request body for editing a draft item."""
    suggested_qty: Optional[int] = Field(None, ge=1, description="Manual quantity override")
    coverage_days: Optional[int] = Field(None, ge=7, le=180, description="Coverage days (7-180)")


class EditDraftItemResponse(BaseModel):
    """Response after editing a draft item."""
    id: str
    suggested_qty: int
    user_edited_qty: Optional[int]
    is_user_edited: bool
    coverage_days: int
    total_price: Optional[float]
    message: str


# ============================================================
# ENDPOINTS
# ============================================================

@router.get("", response_model=List[VendorDraft])
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
def get_vendor_drafts(
    request: Request,
    store_id: UUID4 = Query(..., description="Store UUID"),
    status: Optional[Literal["draft", "converted", "expired"]] = Query("draft", description="Draft status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all vendor drafts for a store.
    """
    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Store not found or you don't have permission."
        )

    service = VendorDraftService(db)
    drafts = service.get_vendor_drafts(str(store_id), status)
    return drafts


@router.get("/{draft_id}", response_model=VendorDraftDetail)
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
def get_vendor_draft_detail(
    request: Request,
    draft_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed view of a specific vendor draft including all items.
    """
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    service = VendorDraftService(db)
    draft = service.get_draft_detail(str(draft_id))
    
    if not draft:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )
    
    return draft


@router.put("/{draft_id}/items/{item_id}", response_model=EditDraftItemResponse)
def edit_draft_item(
    draft_id: UUID4,
    item_id: UUID4,
    edit_request: EditDraftItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Edit a draft item's quantity or coverage days.
    
    Behavior:
    - If coverage_days changes → recalculate suggested_qty using stored AI reasoning
    - If suggested_qty changes → save as user override (is_user_edited = true)
    - If both change → use user's qty (manual override wins)
    
    Body:
        - suggested_qty: Manual quantity override (optional)
        - coverage_days: New coverage days (optional, triggers recalculation)
    """
    # Get draft
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied.")

    # Get item
    item = db.query(VendorDraftItem).filter(
        VendorDraftItem.id == item_id,
        VendorDraftItem.vendor_draft_id == draft_id
    ).first()
    
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Draft item {item_id} not found in draft {draft_id}"
        )
    
    message = ""
    
    # CASE 1: User is manually overriding quantity (with or without coverage change)
    if edit_request.suggested_qty is not None:
        item.user_edited_qty = edit_request.suggested_qty
        item.is_user_edited = True
        message = f"Quantity manually set to {edit_request.suggested_qty} units"
        
        # Also update coverage if provided
        if edit_request.coverage_days is not None:
            item.coverage_days = edit_request.coverage_days
            message += f" with {edit_request.coverage_days} days coverage"
        
        # Recalculate total price
        final_qty = edit_request.suggested_qty
    
    # CASE 2: Only coverage_days changed → recalculate suggested_qty
    elif edit_request.coverage_days is not None:
        old_coverage = item.coverage_days or 30
        new_coverage = edit_request.coverage_days
        item.coverage_days = new_coverage
        
        # Recalculate using stored AI reasoning
        reasoning = item.ai_reasoning or {}
        base_sales = float(reasoning.get("base_sales", 0))
        trend_factor = float(reasoning.get("trend_factor", 1.0))
        seasonal_factor = float(reasoning.get("seasonal_factor", 1.0))
        safety_days = float(reasoning.get("safety_days", 7))
        current_stock = item.current_stock or 0
        moq = item.moq
        
        if base_sales > 0:
            # Same formula as ReorderEngine
            new_qty = (
                base_sales * trend_factor * seasonal_factor * new_coverage
            ) + (base_sales * safety_days) - current_stock
            
            new_qty = max(1, math.ceil(new_qty))  # At least 1
            
            # Apply MOQ if exists
            if moq and moq > 0 and new_qty < moq:
                new_qty = moq
            
            item.suggested_qty = new_qty
            message = f"Coverage changed to {new_coverage} days → quantity recalculated to {new_qty} units"
        else:
            # No sales data to recalculate — just scale proportionally
            if old_coverage > 0:
                scale = new_coverage / old_coverage
                new_qty = max(1, math.ceil(item.suggested_qty * scale))
                item.suggested_qty = new_qty
                message = f"Coverage changed to {new_coverage} days → quantity scaled to {new_qty} units"
            else:
                message = f"Coverage changed to {new_coverage} days (quantity unchanged — no sales data)"
        
        # Reset user edit since AI recalculated
        item.user_edited_qty = None
        item.is_user_edited = False
        final_qty = item.suggested_qty
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either suggested_qty or coverage_days to update"
        )
    
    # Recalculate total price
    if item.unit_price:
        item.total_price = final_qty * float(item.unit_price)
    
    # Update the parent draft totals
    _update_draft_totals(db, draft_record)
    
    db.commit()
    db.refresh(item)
    
    print(f"📝 Draft item updated: {message}")
    
    return EditDraftItemResponse(
        id=str(item.id),
        suggested_qty=item.suggested_qty,
        user_edited_qty=item.user_edited_qty,
        is_user_edited=item.is_user_edited,
        coverage_days=item.coverage_days,
        total_price=float(item.total_price) if item.total_price else None,
        message=message
    )


def _update_draft_totals(db: Session, draft: VendorDraftModel):
    """
    Recalculate draft totals after an item is edited.
    """
    items = db.query(VendorDraftItem).filter(
        VendorDraftItem.vendor_draft_id == draft.id
    ).all()
    
    total_qty = 0
    total_cost = 0.0
    
    for item in items:
        # Use final_qty (user override or AI suggestion)
        qty = item.user_edited_qty if item.is_user_edited and item.user_edited_qty else item.suggested_qty
        total_qty += qty
        if item.unit_price:
            total_cost += qty * float(item.unit_price)
    
    draft.total_quantity = total_qty
    draft.total_cost = total_cost
    draft.total_items = len(items)


@router.post("/{draft_id}/convert-to-po", response_model=ConvertToPOResponse)
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
def convert_draft_to_po(
    request: Request,
    draft_id: UUID4,
    po_request: ConvertToPORequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Convert vendor draft to Purchase Order.
    """
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    service = VendorDraftService(db)
    
    try:
        po = service.convert_to_purchase_order(
            draft_id=str(draft_id),
            edited_quantities=po_request.edited_quantities,
            notes=po_request.notes
        )
        return po
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{draft_id}")
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
def delete_vendor_draft(
    request: Request,
    draft_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a vendor draft.
    """
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied.")

    service = VendorDraftService(db)
    deleted = service.delete_draft(str(draft_id))
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )
    
    return {"message": "Vendor draft deleted successfully", "draft_id": str(draft_id)}


@router.post("/{draft_id}/chat", response_model=dict)
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
async def chat_about_draft(
    request: Request,
    draft_id: UUID4,
    message: str = Query(..., min_length=3, max_length=500),
    product_id: Optional[UUID4] = Query(None, description="Ask about specific product in draft"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Ask questions about a specific vendor draft.
    """
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied.")

    service = VendorDraftService(db)
    draft = service.get_draft_detail(str(draft_id))
    
    if not draft:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )
    
    # Prepare context
    vendor_draft_data = {
        "vendor_name": draft["vendor_name"],
        "total_products": draft["total_products"],
        "total_quantity": draft["total_quantity"],
        "estimated_cost": draft["estimated_cost"],
        "lead_time_days": draft.get("vendor_lead_time")
    }
    
    product_data = {}
    draft_reasoning = {}
    
    if product_id:
        item = next((i for i in draft["items"] if i["product_id"] == str(product_id)), None)
        if item:
            product_data = {
                "title": item["product_name"],
                "sku": item["sku"],
                "current_stock": item["current_stock"],
                "suggested_qty": item["suggested_qty"],
                "risk_level": item["risk_level"],
                "daily_sales": item["daily_sales"]
            }
            draft_reasoning = item.get("ai_reasoning", {})
    
    ai_client = AIClient()
    response_text = await ai_client.explain_inventory_reasoning(
        user_question=message,
        product_data=product_data,
        draft_reasoning=draft_reasoning,
        vendor_draft_data=vendor_draft_data
    )
    
    return {
        "response": response_text,
        "draft_id": str(draft_id),
        "context": {
            "vendor": vendor_draft_data,
            "product": product_data if product_data else None
        }
    }