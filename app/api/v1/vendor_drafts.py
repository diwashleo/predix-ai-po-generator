#app/api/v1/vendor_drafts.py

from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from typing import List, Optional, Dict, Literal
from sqlalchemy.orm import Session
from pydantic import UUID4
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
from app.api.dependencies.auth import get_current_user
from app.services.ai.client import AIClient

router = APIRouter(prefix="/vendor-drafts", tags=["vendor-drafts"])


@router.get("", response_model=List[VendorDraft])
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
def get_vendor_drafts(
    request: Request, # required by limiter
    store_id: UUID4 = Query(..., description="Store UUID"),
    status: Optional[Literal["draft", "converted", "expired"]] = Query("draft", description="Draft status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all vendor drafts for a store.
    
    Query params:
        - store_id: Store UUID
        - status: draft/converted/expired (default: draft)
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
    request: Request, # required by limiter
    draft_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed view of a specific vendor draft including all items.
    """

    # First, get the draft to find its store_id
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK - verify user owns this draft's store
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to access this draft."
        )

    service = VendorDraftService(db)
    draft = service.get_draft_detail(str(draft_id))
    
    if not draft:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )
    
    return draft


@router.post("/{draft_id}/convert-to-po", response_model=ConvertToPOResponse)
@limiter.limit(settings.RATE_LIMIT_DRAFTS)
def convert_draft_to_po(
    request: Request, # required by limiter
    draft_id: UUID4,
    po_request: ConvertToPORequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Convert vendor draft to Purchase Order.
    
    Body:
        - edited_quantities: Optional dict of {product_id: new_quantity}
        - notes: Optional PO notes
    """

    # First, get the draft to find its store_id
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK - verify user owns this draft's store
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to convert this draft."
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
    request: Request, # required by limiter
    draft_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a vendor draft (user doesn't want to proceed).
    """

    # First, get the draft to find its store_id
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK - verify user owns this draft's store
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to delete this draft."
        )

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
    request: Request, # required by limiter
    draft_id: UUID4,
    message: str = Query(..., min_length=3, max_length=500),
    product_id: Optional[UUID4] = Query(None, description="Ask about specific product in draft"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Ask questions about a specific vendor draft.
    
    This is a convenience endpoint that automatically loads draft context.
    
    Query params:
        - message: User's question
        - product_id: Optional - ask about specific product in draft
    
    Examples:
    - "Why are these quantities so high?"
    - "What's the total cost breakdown?"
    - "How was the Winter Jacket quantity calculated?"
    """

    # First, get the draft to find its store_id
    draft_record = db.query(VendorDraftModel).filter(VendorDraftModel.id == draft_id).first()
    
    if not draft_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )

    # SECURITY CHECK - verify user owns this draft's store
    store = db.query(Store).filter(
        Store.id == draft_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to chat about this draft."
        )

    # Get draft detail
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
    
    # If asking about specific product
    if product_id:
        # Find the product in draft items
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
    
    # Generate AI response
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