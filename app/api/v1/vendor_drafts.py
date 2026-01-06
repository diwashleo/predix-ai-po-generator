from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.schemas.vendor_draft import (
    VendorDraftResponse,
    VendorDraftDetailResponse,
    ConvertToPORequest,
    ConvertToPOResponse
)
from app.services.vendor_draft_service import VendorDraftService

router = APIRouter()


@router.get("", response_model=List[VendorDraftResponse])
async def get_vendor_drafts(
    store_id: str,
    status: Optional[str] = "draft",
    db: AsyncSession = Depends(get_db)
):
    """
    Get all vendor drafts for a store.
    
    Query params:
        - store_id: Store UUID
        - status: draft/converted/expired (default: draft)
    """
    service = VendorDraftService(db)
    drafts = await service.get_vendor_drafts(store_id, status)
    return drafts


@router.get("/{draft_id}", response_model=VendorDraftDetailResponse)
async def get_vendor_draft_detail(
    draft_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed view of a specific vendor draft including all items.
    """
    service = VendorDraftService(db)
    draft = await service.get_draft_detail(draft_id)
    
    if not draft:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )
    
    return draft


@router.post("/{draft_id}/convert-to-po", response_model=ConvertToPOResponse)
async def convert_draft_to_po(
    draft_id: str,
    request: ConvertToPORequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Convert vendor draft to Purchase Order.
    
    Body:
        - edited_quantities: Optional dict of {product_id: new_quantity}
        - notes: Optional PO notes
    """
    service = VendorDraftService(db)
    
    try:
        po = await service.convert_to_purchase_order(
            draft_id=draft_id,
            edited_quantities=request.edited_quantities,
            notes=request.notes
        )
        return po
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{draft_id}")
async def delete_vendor_draft(
    draft_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a vendor draft (user doesn't want to proceed).
    """
    service = VendorDraftService(db)
    
    deleted = await service.delete_draft(draft_id)
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vendor draft {draft_id} not found"
        )
    
    return {"message": "Vendor draft deleted successfully", "draft_id": draft_id}