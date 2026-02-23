"""
app/api/v1/purchase_orders.py
Purchase Order API endpoints.
Handles PO listing, detail, sharing, and PDF download.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse
from typing import List, Optional, Literal
from sqlalchemy.orm import Session
from pydantic import UUID4
from app.db.session import get_db
from app.models.purchase_order import (
    PurchaseOrderResponse,
    PurchaseOrderDetailResponse
)
from app.services.purchase_order_service import PurchaseOrderService
from app.db.models.store import Store
from app.db.models.user import User
from app.db.models.purchase_orders import PurchaseOrder
from app.api.dependencies.auth import get_current_user

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])


@router.get("", response_model=List[PurchaseOrderResponse])
def get_purchase_orders(
    store_id: UUID4 = Query(..., description="Store UUID"),
    status: Optional[Literal["created", "shared"]] = Query(None, description="Filter by status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get all purchase orders for a store.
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

    service = PurchaseOrderService(db)
    pos = service.get_purchase_orders(str(store_id), status)
    return pos


@router.get("/{po_id}", response_model=PurchaseOrderDetailResponse)
def get_purchase_order_detail(
    po_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get detailed view of a specific purchase order.
    """
    po_record = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    
    if not po_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == po_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to access this purchase order."
        )

    service = PurchaseOrderService(db)
    po = service.get_po_detail(str(po_id))
    
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return po


@router.get("/{po_id}/pdf")
def download_po_pdf(
    po_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Download PO as branded PDF.
    Requires authentication.
    """
    po_record = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    
    if not po_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == po_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )

    service = PurchaseOrderService(db)
    
    try:
        pdf_path = service.generate_po_pdf(str(po_id))
        return FileResponse(
            pdf_path,
            media_type="application/pdf",
            filename=f"{po_record.po_number}.pdf"
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.post("/{po_id}/share")
def share_purchase_order(
    po_id: UUID4,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Generate a shareable link for a purchase order.
    
    Returns a public URL that vendors can open without logging in.
    Link expires after 30 days. Re-calling this returns the existing
    link if it hasn't expired yet.
    
    Returns:
        share_token: Token for the link
        share_url: Full URL to share with vendor
        expires_at: When the link expires
        is_new: Whether a new link was generated
    """
    po_record = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    
    if not po_record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == po_record.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied."
        )
    
    service = PurchaseOrderService(db)
    
    try:
        result = service.generate_share_link(str(po_id))
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )