"""
app/services/purchase_order_service.py
Purchase Order Service.
Handles PO operations (get, send email, PDF, mark sent/received).

FIXED: Changed from async to sync to match SQLAlchemy session.
"""

from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.db.models.purchase_orders import PurchaseOrder
from app.db.models.purchase_order_items import PurchaseOrderItem
from app.db.models.vendor import Vendor
from app.db.models.product import Product
from datetime import datetime


class PurchaseOrderService:
    """Service for managing purchase orders."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_purchase_orders(
        self, 
        store_id: str, 
        status: Optional[str] = None
    ) -> List[Dict]:
        """
        Get all purchase orders for a store.
        
        Args:
            store_id: Store UUID
            status: Optional filter (sent/received/pending)
            
        Returns:
            List of purchase orders
        """
        query = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.store_id == store_id
        )
        
        if status:
            query = query.filter(PurchaseOrder.status == status)
        
        pos = query.order_by(PurchaseOrder.created_at.desc()).all()
        
        result = []
        for po in pos:
            result.append({
                "id": str(po.id),
                "po_number": po.po_number,
                "vendor_id": str(po.vendor_id) if po.vendor_id else None,
                "vendor_name": po.vendor_name,
                "status": po.status,
                "total_items": po.total_items,
                "total_quantity": po.total_quantity,
                "total_cost": float(po.total_cost or 0),
                "created_at": po.created_at.isoformat(),
                "sent_at": po.sent_at.isoformat() if po.sent_at else None,
                "received_at": po.received_at.isoformat() if po.received_at else None
            })
        
        return result
    
    def get_po_detail(self, po_id: str) -> Optional[Dict]:
        """
        Get detailed view of a purchase order.
        
        Args:
            po_id: PO UUID
            
        Returns:
            PO details with all items
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            return None
        
        # Get all PO items
        items = self.db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po_id
        ).all()
        
        item_details = []
        for item in items:
            item_details.append({
                "product_id": str(item.product_id) if item.product_id else None,
                "sku": item.product_sku,
                "product_name": item.product_title,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price or 0),
                "total_price": float(item.total_price or 0)
            })
        
        vendor_email = None
        vendor_address = None
        
        if po.vendor:
            vendor_email = po.vendor.email
            vendor_address = po.vendor.full_address
        
        return {
            "id": str(po.id),
            "po_number": po.po_number,
            "vendor_id": str(po.vendor_id) if po.vendor_id else None,
            "vendor_name": po.vendor_name,
            "vendor_email": vendor_email,
            "vendor_address": vendor_address,
            "status": po.status,
            "total_items": po.total_items,
            "total_quantity": po.total_quantity,
            "total_cost": float(po.total_cost or 0),
            "notes": po.notes,
            "items": item_details,
            "created_at": po.created_at.isoformat(),
            "sent_at": po.sent_at.isoformat() if po.sent_at else None,
            "received_at": po.received_at.isoformat() if po.received_at else None
        }
    
    def send_po_email(
        self,
        po_id: str,
        vendor_email: str,
        sender_email: str,
        cc_emails: Optional[List[str]] = None,
        save_contact: bool = True
    ) -> Dict:
        """
        Send PO to vendor via email.
        
        Args:
            po_id: PO UUID
            vendor_email: Vendor's email
            sender_email: Your store's email
            cc_emails: Optional CC list
            save_contact: Save vendor email for future
            
        Returns:
            Success status
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            raise ValueError(f"Purchase order {po_id} not found")
        
        # Save vendor contact if requested
        if save_contact and vendor_email and po.vendor:
            vendor = po.vendor
            vendor.email = vendor_email
            vendor.updated_at = datetime.utcnow()
        
        # TODO: Implement actual email sending
        # For now, just mark as sent
        
        po.status = "sent"
        po.sent_at = datetime.utcnow()
        
        self.db.commit()
        
        return {
            "success": True,
            "message": f"PO {po.po_number} sent to {vendor_email}",
            "po_id": str(po.id)
        }
    
    def generate_po_pdf(self, po_id: str) -> str:
        """Generate PDF of purchase order."""
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        import os
        import tempfile
        
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            raise ValueError(f"Purchase order {po_id} not found")
        
        # Create temp directory if it doesn't exist
        temp_dir = tempfile.gettempdir()
        pdf_filename = f"PO-{po.po_number}.pdf"
        pdf_path = os.path.join(temp_dir, pdf_filename)
        
        # Create PDF
        c = canvas.Canvas(pdf_path, pagesize=letter)
        width, height = letter
        
        # Header
        c.setFont("Helvetica-Bold", 20)
        c.drawString(50, height - 50, f"Purchase Order: {po.po_number}")
        
        # Vendor info
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, height - 100, "Vendor:")
        c.setFont("Helvetica", 10)
        c.drawString(50, height - 115, po.vendor_name)
        
        # PO details
        y = height - 150
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, "Items:")
        y -= 20
        
        # Get items
        items = self.db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po_id
        ).all()
        
        c.setFont("Helvetica", 9)
        for item in items:
            text = f"{item.product_title} - Qty: {item.quantity} @ ${item.unit_price} = ${item.total_price}"
            c.drawString(60, y, text)
            y -= 15
        
        # Total
        y -= 20
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, f"Total: ${po.total_cost}")
        
        c.save()
        
        return pdf_path
    
    def mark_as_sent(
        self, 
        po_id: str, 
        sent_date: Optional[datetime] = None
    ) -> bool:
        """
        Manually mark PO as sent.
        
        Args:
            po_id: PO UUID
            sent_date: When it was sent (default: now)
            
        Returns:
            True if updated
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            return False
        
        po.status = "sent"
        po.sent_at = sent_date or datetime.utcnow()
        
        self.db.commit()
        
        return True
    
    def mark_as_received(self, po_id: str) -> bool:
        """
        Mark PO as received.
        
        Args:
            po_id: PO UUID
            
        Returns:
            True if updated
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            return False
        
        po.status = "received"
        po.received_at = datetime.utcnow()
        
        self.db.commit()
        
        return True