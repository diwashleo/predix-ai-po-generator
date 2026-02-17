"""
app/services/vendor_draft_service.py
Vendor Draft Service.
Handles vendor draft operations (get, convert to PO, delete).

FIXED: Changed from async to sync to match SQLAlchemy session.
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
        
        Args:
            store_id: Store UUID
            status: draft/converted/expired
            
        Returns:
            List of vendor drafts with summary info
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
                "product_id": str(item.product_id),
                "sku": item.product.sku or "",  # ✅ FIXED: Default to empty string if None
                "product_name": item.product.title,
                "suggested_qty": item.suggested_qty,
                "current_stock": item.current_stock,
                "risk_level": item.risk_level,
                "daily_sales": float(item.daily_sales or 0),
                "ai_reasoning": item.ai_reasoning or {}
            })
        
        return {
            "id": str(draft.id),
            "vendor_id": str(draft.vendor_id),
            "vendor_name": draft.vendor.name,
            "vendor_lead_time": draft.vendor.lead_time_days,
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
        
        Args:
            draft_id: Draft UUID
            edited_quantities: Dict of {product_id: new_quantity}
            notes: Optional PO notes
            
        Returns:
            Created PO details
        """
        from sqlalchemy.exc import IntegrityError  # ← ADD THIS IMPORT AT TOP
        
        # Get draft
        draft = self.db.query(VendorDraft).filter(
            VendorDraft.id == draft_id
        ).first()
        
        if not draft:
            raise ValueError(f"Draft {draft_id} not found")
        
        if draft.status != "draft":
            raise ValueError(f"Draft is already {draft.status}")
        
        # Get draft items
        draft_items = self.db.query(VendorDraftItem).filter(
            VendorDraftItem.vendor_draft_id == draft_id
        ).all()
        
        if not draft_items:
            raise ValueError("Draft has no items")
        
        # ==========================================
        # RETRY LOGIC FOR PO NUMBER GENERATION
        # ==========================================
        max_retries = 3
        purchase_order = None
        
        for retry_attempt in range(max_retries):
            try:
                # Generate PO number (new attempt each retry)
                po_number = self._generate_po_number(draft.store_id)
                
                # Create Purchase Order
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
                    status="draft",
                    total_items=len(draft_items),
                    notes=notes,
                    created_at=datetime.utcnow()
                )
                
                self.db.add(purchase_order)
                
                # Create PO items
                for draft_item in draft_items:
                    product = draft_item.product
                    
                    # Use edited quantity if provided
                    quantity = edited_quantities.get(
                        str(draft_item.product_id), 
                        draft_item.suggested_qty
                    ) if edited_quantities else draft_item.suggested_qty
                    
                    unit_price = product.unit_cost or 0.0
                    item_total = quantity * unit_price
                    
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
                
                # Update PO totals
                purchase_order.total_quantity = total_quantity
                purchase_order.total_cost = total_cost
                
                # Mark draft as converted
                draft.status = "converted"
                draft.converted_to_po_id = str(po_id)  # Store as string
                draft.converted_at = datetime.utcnow()
                
                # Try to commit
                self.db.commit()
                
                # If we got here, success! Break out of retry loop
                print(f"✅ PO {po_number} created successfully (attempt {retry_attempt + 1})")
                break
                
            except IntegrityError as e:
                # PO number collision detected
                self.db.rollback()
                
                if retry_attempt < max_retries - 1:
                    # Not the last attempt, try again
                    print(f"⚠️  PO number collision on attempt {retry_attempt + 1}, retrying...")
                    continue
                else:
                    # Last attempt failed
                    print(f"❌ Failed to generate unique PO number after {max_retries} attempts")
                    raise ValueError(
                        f"Failed to create unique PO number after {max_retries} attempts. "
                        "Please try again or contact support."
                    ) from e
            
            except Exception as e:
                # Any other error
                self.db.rollback()
                print(f"❌ Error creating PO: {e}")
                raise ValueError(f"Failed to create Purchase Order: {str(e)}") from e
        
        # If purchase_order is None, something went very wrong
        if purchase_order is None:
            raise ValueError("Failed to create Purchase Order - unexpected error")
        
        # Refresh to get latest data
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
        """
        Delete a vendor draft.
        
        Args:
            draft_id: Draft UUID
            
        Returns:
            True if deleted, False if not found
        """
        draft = self.db.query(VendorDraft).filter(
            VendorDraft.id == draft_id
        ).first()
        
        if not draft:
            return False
        
        # Delete draft items first (cascade should handle this)
        self.db.query(VendorDraftItem).filter(
            VendorDraftItem.vendor_draft_id == draft_id
        ).delete()
        
        # Delete draft
        self.db.delete(draft)
        self.db.commit()
        
        return True
    
    def _generate_po_number(self, store_id: str) -> str:
        """
        Generate unique PO number: PO-2025-001
        
        Args:
            store_id: Store UUID
            
        Returns:
            PO number string
            
        Note:
            This generates a candidate number. The unique constraint on 
            po_number will enforce uniqueness. If collision occurs,
            the caller should retry.
        """
        year = datetime.utcnow().year
        
        # Try up to 10 different numbers
        for attempt in range(10):
            # Count existing POs for this year
            count = self.db.query(PurchaseOrder).filter(
                and_(
                    PurchaseOrder.store_id == store_id,
                    PurchaseOrder.po_number.like(f"PO-{year}-%")
                )
            ).count()
            
            # Generate next number with attempt offset
            next_number = count + 1 + attempt
            po_number = f"PO-{year}-{next_number:03d}"
            
            # Double-check this number doesn't exist
            existing = self.db.query(PurchaseOrder).filter(
                PurchaseOrder.po_number == po_number
            ).first()
            
            if not existing:
                return po_number
        
        # If we exhausted all attempts, use timestamp as fallback
        import time
        timestamp = int(time.time() * 1000) % 100000  # Last 5 digits of ms timestamp
        fallback_number = f"PO-{year}-{timestamp}"
        
        print(f"⚠️  Using fallback PO number: {fallback_number}")
        return fallback_number