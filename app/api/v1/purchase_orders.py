from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.schemas.purchase_order import (
    PurchaseOrderResponse,
    PurchaseOrderDetailResponse,
    SendPOEmailRequest,
    MarkSentRequest
)
from app.services.purchase_order_service import PurchaseOrderService

router = APIRouter()


@router.get("", response_model=List[PurchaseOrderResponse])
async def get_purchase_orders(
    store_id: str,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all purchase orders for a store.
    
    Query params:
        - store_id: Store UUID
        - status: sent/received/pending (optional filter)
    """
    service = PurchaseOrderService(db)
    pos = await service.get_purchase_orders(store_id, status)
    return pos


@router.get("/{po_id}", response_model=PurchaseOrderDetailResponse)
async def get_purchase_order_detail(
    po_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed view of a specific purchase order.
    """
    service = PurchaseOrderService(db)
    po = await service.get_po_detail(po_id)
    
    if not po:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return po


@router.post("/{po_id}/send-email")
async def send_po_email(
    po_id: str,
    request: SendPOEmailRequest,
    db: AsyncSession = Depends(get_db)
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
        result = await service.send_po_email(
            po_id=po_id,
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
async def download_po_pdf(
    po_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Download PO as PDF.
    """
    service = PurchaseOrderService(db)
    
    try:
        pdf_path = await service.generate_po_pdf(po_id)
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
async def mark_po_sent(
    po_id: str,
    request: MarkSentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Manually mark PO as sent (if not emailed through system).
    """
    service = PurchaseOrderService(db)
    
    result = await service.mark_as_sent(po_id, request.sent_date)
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return {"message": "Purchase order marked as sent", "po_id": po_id}


@router.put("/{po_id}/mark-received")
async def mark_po_received(
    po_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Mark PO as received.
    """
    service = PurchaseOrderService(db)
    
    result = await service.mark_as_received(po_id)
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase order {po_id} not found"
        )
    
    return {"message": "Purchase order marked as received", "po_id": po_id}