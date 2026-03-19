"""
app/services/vendor_draft_service.py
Vendor Draft Service.
Handles vendor draft operations (get, convert to PO, delete).
"""

from typing import List, Optional, Dict
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from app.db.models.vendor_drafts import VendorDraft
from app.db.models.vendor_draft_items import VendorDraftItem
from app.db.models.vendor import Vendor
from app.db.models.product import Product
from app.db.models.purchase_orders import PurchaseOrder
from app.db.models.purchase_order_items import PurchaseOrderItem
from datetime import datetime
import uuid


class VendorDraftService:
    """Service for managing vendor drafts."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_vendor_drafts(
        self, 
        store_id: str, 
        status: str = "draft"
    ) -> List[Dict]:
        """
        Get all vendor drafts for a store.
        """
        drafts = self.db.query(VendorDraft).options(
            joinedload(VendorDraft.vendor)
        ).filter(
            and_(
                VendorDraft.store_id == store_id,
                VendorDraft.status == status
            )
        ).all()
        
        result = []
        for draft in drafts:
            result.append({
                "id": str(draft.id),
                "vendor_id": str(draft.vendor_id),
                "vendor_name": draft.vendor.name,
                "status": draft.status,
                "total_products": draft.total_products,
                "total_quantity": draft.total_quantity,
                "estimated_cost": float(draft.estimated_cost or 0),
                "created_at": draft.created_at.isoformat(),
                "expires_at": draft.expires_at.isoformat()
            })
        
        return result
    
    def get_draft_detail(self, draft_id: str) -> Optional[Dict]:
        """Get detailed view of a vendor draft including all items."""
        
        draft = self.db.query(VendorDraft).filter(
            VendorDraft.id == draft_id
        ).first()
    
        if not draft:
            return None
        
        # Get all draft items with product details
        items = self.db.query(VendorDraftItem).join(Product).filter(
            VendorDraftItem.vendor_draft_id == draft_id
        ).all()
        
        item_details = []
        for item in items:
            item_details.append({
                "id": str(item.id),
                "product_id": str(item.product_id),
                "sku": item.product.sku or "",
                "product_name": item.product.title,
                "suggested_qty": item.suggested_qty,
                "user_edited_qty": item.user_edited_qty,
                "is_user_edited": item.is_user_edited or False,
                "coverage_days": item.coverage_days or 30,
                "current_stock": item.current_stock,
                "risk_level": item.risk_level,
                "daily_sales": float(item.daily_sales or 0),
                "unit_price": float(item.unit_price or 0),
                "total_price": float(item.total_price or 0),
                "ai_reasoning": item.ai_reasoning or {}
            })
        
        return {
            "id": str(draft.id),
            "vendor_id": str(draft.vendor_id),
            "vendor_name": draft.vendor.name,
            "vendor_lead_time": draft.vendor.lead_time_days,
            "vendor_coverage_days": draft.vendor.default_coverage_days or 30,
            "status": draft.status,
            "total_products": draft.total_products,
            "total_quantity": draft.total_quantity,
            "estimated_cost": float(draft.estimated_cost or 0),
            "items": item_details,
            "created_at": draft.created_at.isoformat(),
            "expires_at": draft.expires_at.isoformat()
        }
    
    def convert_to_purchase_order(
        self,
        draft_id: str,
        edited_quantities: Optional[Dict[str, int]] = None,
        notes: Optional[str] = None
    ) -> Dict:
        """
        Convert vendor draft to Purchase Order.
        Uses final_qty (user override or AI suggestion) for each item.
        """
        draft = self.db.query(VendorDraft).filter(
            VendorDraft.id == draft_id
        ).first()
        
        if not draft:
            raise ValueError(f"Draft {draft_id} not found")
        
        if draft.status != "draft":
            raise ValueError(f"Draft is already {draft.status}")
        
        draft_items = self.db.query(VendorDraftItem).filter(
            VendorDraftItem.vendor_draft_id == draft_id
        ).all()
        
        if not draft_items:
            raise ValueError("Draft has no items")
        
        max_retries = 3
        purchase_order = None
        
        for retry_attempt in range(max_retries):
            try:
                po_number = self._generate_po_number(draft.store_id)
                po_id = str(uuid.uuid4())
                
                total_quantity = 0
                total_cost = 0.0
                
                purchase_order = PurchaseOrder(
                    id=po_id,
                    po_number=po_number,
                    store_id=draft.store_id,
                    vendor_id=draft.vendor_id,
                    vendor_draft_id=draft_id,
                    vendor_name=draft.vendor.name,
                    vendor_lead_time_days=draft.vendor.lead_time_days,
                    status="created",
                    total_items=len(draft_items),
                    notes=notes,
                    created_at=datetime.utcnow()
                )
                
                self.db.add(purchase_order)
                
                for draft_item in draft_items:
                    product = draft_item.product
                    
                    # Use final_qty: user override if edited, otherwise AI suggestion
                    if draft_item.is_user_edited and draft_item.user_edited_qty is not None:
                        quantity = draft_item.user_edited_qty
                    elif edited_quantities and str(draft_item.product_id) in edited_quantities:
                        quantity = edited_quantities[str(draft_item.product_id)]
                    else:
                        quantity = draft_item.suggested_qty
                    
                    unit_price = product.unit_cost or 0.0
                    item_total = quantity * float(unit_price)
                    
                    po_item = PurchaseOrderItem(
                        id=str(uuid.uuid4()),
                        purchase_order_id=po_id,
                        product_id=draft_item.product_id,
                        product_title=product.title,
                        product_sku=product.sku,
                        quantity=quantity,
                        unit_price=unit_price,
                        total_price=item_total,
                        stock_before=product.current_stock
                    )
                    
                    self.db.add(po_item)
                    
                    total_quantity += quantity
                    total_cost += item_total
                
                purchase_order.total_quantity = total_quantity
                purchase_order.total_cost = total_cost
                
                # Calculate expected delivery from vendor lead time
                if draft.vendor.lead_time_days:
                    from datetime import timedelta
                    purchase_order.expected_delivery_date = (
                        datetime.utcnow() + timedelta(days=draft.vendor.lead_time_days)
                    )
                
                draft.status = "converted"
                draft.converted_to_po_id = str(po_id)
                draft.converted_at = datetime.utcnow()
                
                self.db.commit()
                
                print(f"✅ PO {po_number} created successfully (attempt {retry_attempt + 1})")
                break
                
            except IntegrityError as e:
                self.db.rollback()
                if retry_attempt < max_retries - 1:
                    print(f"⚠️  PO number collision on attempt {retry_attempt + 1}, retrying...")
                    continue
                else:
                    raise ValueError(
                        f"Failed to create unique PO number after {max_retries} attempts."
                    ) from e
            except Exception as e:
                self.db.rollback()
                raise ValueError(f"Failed to create Purchase Order: {str(e)}") from e
        
        if purchase_order is None:
            raise ValueError("Failed to create Purchase Order - unexpected error")
        
        self.db.refresh(purchase_order)
        
        return {
            "po_id": str(purchase_order.id),
            "po_number": purchase_order.po_number,
            "vendor_name": draft.vendor.name,
            "total_items": len(draft_items),
            "total_quantity": total_quantity,
            "total_cost": float(total_cost),
            "message": f"Purchase Order {purchase_order.po_number} created successfully"
        }
    
    def delete_draft(self, draft_id: str) -> bool:
        """Delete a vendor draft."""
        draft = self.db.query(VendorDraft).filter(
            VendorDraft.id == draft_id
        ).first()
        
        if not draft:
            return False
        
        self.db.query(VendorDraftItem).filter(
            VendorDraftItem.vendor_draft_id == draft_id
        ).delete()
        
        self.db.delete(draft)
        self.db.commit()
        
        return True
    
    def _generate_po_number(self, store_id: str) -> str:
        """Generate unique PO number: PO-2026-001"""
        year = datetime.utcnow().year
        
        for attempt in range(10):
            count = self.db.query(PurchaseOrder).filter(
                and_(
                    PurchaseOrder.store_id == store_id,
                    PurchaseOrder.po_number.like(f"PO-{year}-%")
                )
            ).count()
            
            next_number = count + 1 + attempt
            po_number = f"PO-{year}-{next_number:03d}"
            
            existing = self.db.query(PurchaseOrder).filter(
                PurchaseOrder.po_number == po_number
            ).first()
            
            if not existing:
                return po_number
        
        import time
        timestamp = int(time.time() * 1000) % 100000
        fallback_number = f"PO-{year}-{timestamp}"
        print(f"⚠️  Using fallback PO number: {fallback_number}")
        return fallback_number