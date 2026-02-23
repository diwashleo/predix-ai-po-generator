"""
app/api/v1/public.py
Public endpoints (no authentication required).

These endpoints are accessible by anyone with the correct token/link.
Currently handles shareable purchase order links for vendors.
"""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from fastapi import Depends
from app.db.session import get_db
from app.services.purchase_order_service import PurchaseOrderService

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/po/{share_token}")
def get_shared_purchase_order(
    share_token: str,
    db: Session = Depends(get_db)
):
    """
    Get purchase order details via shareable link.
    
    NO AUTHENTICATION REQUIRED.
    This is the endpoint vendors use to view a PO shared with them.
    
    Returns:
        - PO details if token valid and not expired
        - Expired message if token expired
        - 404 if token not found
    
    Path params:
        share_token: The token from the share URL
    """
    service = PurchaseOrderService(db)
    result = service.get_public_po(share_token)
    
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found. The link may be invalid."
        )
    
    # Check if expired
    if result.get("expired"):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail=f"This purchase order link has expired. Please contact the buyer for an updated link."
        )
    
    return result


@router.get("/po/{share_token}/pdf")
def download_shared_po_pdf(
    share_token: str,
    db: Session = Depends(get_db)
):
    """
    Download PDF of a shared purchase order.
    
    NO AUTHENTICATION REQUIRED.
    Vendors can download the PO as a branded PDF.
    
    Path params:
        share_token: The token from the share URL
    
    Returns:
        PDF file download
    """
    service = PurchaseOrderService(db)
    
    pdf_path = service.generate_public_po_pdf(share_token)
    
    if pdf_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found or link has expired."
        )
    
    # Get PO number for filename
    from app.db.models.purchase_orders import PurchaseOrder
    po = db.query(PurchaseOrder).filter(
        PurchaseOrder.share_token == share_token
    ).first()
    
    filename = f"{po.po_number}.pdf" if po else "purchase-order.pdf"
    
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=filename
    )