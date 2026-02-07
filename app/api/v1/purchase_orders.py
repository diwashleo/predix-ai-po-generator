from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse
from typing import List, Optional, Literal
from sqlalchemy.orm import Session
from pydantic import UUID4
from app.db.session import get_db
from app.models.purchase_order import (
    PurchaseOrderResponse,
    PurchaseOrderDetailResponse,
    SendPOEmailRequest,
    MarkSentRequest
)
from app.services.purchase_order_service import PurchaseOrderService

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])


@router.get("", response_model=List[PurchaseOrderResponse])
def get_purchase_orders(
    store_id: UUID4 = Query(..., description="Store UUID"),
    status: Optional[Literal["draft", "sent", "received", "cancelled"]] = Query(None, description="Filter by status"),
    db: Session = Depends(get_db)
):
    """
    Get all purchase orders for a store.
    
    Query params:
        - store_id: Store UUID
        - status: sent/received/pending (optional filter)
    """
    service = PurchaseOrderService(db)
    pos = service.get_purchase_orders(str(store_id), status)
    return pos


@router.get("/{po_id}", response_model=PurchaseOrderDetailResponse)
def get_purchase_order_detail(
    po_id: UUID4,
    db: Session = Depends(get_db)
):
    """
    Get detailed view of a specific purchase order.
    """
    service = PurchaseOrderService(db)
    po = service.get_po_detail(str(po_id))
    
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return po


@router.post("/{po_id}/send-email")
def send_po_email(
    po_id: UUID4,
    request: SendPOEmailRequest,
    db: Session = Depends(get_db)
):
    """
    Send PO to vendor via email.
    
    Body:
        - vendor_email: Vendor's email address
        - sender_email: Your store's email
        - cc_emails: Optional CC list
        - save_contact: Save vendor contact info (default: true)
    """
    service = PurchaseOrderService(db)
    
    try:
        result = service.send_po_email(
            po_id=str(po_id),
            vendor_email=request.vendor_email,
            sender_email=request.sender_email,
            cc_emails=request.cc_emails,
            save_contact=request.save_contact
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{po_id}/pdf")
def download_po_pdf(
    po_id: UUID4,
    db: Session = Depends(get_db)
):
    """
    Download PO as PDF.
    """
    service = PurchaseOrderService(db)
    
    try:
        pdf_path = service.generate_po_pdf(str(po_id))
        return FileResponse(
            pdf_path,
            media_type="application/pdf",
            filename=f"PO-{po_id}.pdf"
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.put("/{po_id}/mark-sent")
def mark_po_sent(
    po_id: UUID4,
    request: MarkSentRequest,
    db: Session = Depends(get_db)
):
    """
    Manually mark PO as sent (if not emailed through system).
    """
    service = PurchaseOrderService(db)
    
    result = service.mark_as_sent(str(po_id), request.sent_date)
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return {"message": "Purchase order marked as sent", "po_id": str(po_id)}


@router.put("/{po_id}/mark-received")
def mark_po_received(
    po_id: UUID4,
    db: Session = Depends(get_db)
):
    """
    Mark PO as received.
    """
    service = PurchaseOrderService(db)
    
    result = service.mark_as_received(str(po_id))
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return {"message": "Purchase order marked as received", "po_id": str(po_id)}