"""
app/services/vendor/vendor_service.py
Vendor Learning Service.
Manages vendor information and learns from draft edits.

FIXED: Updated all queries to use vendor_id instead of vendor string.
"""

from sqlalchemy.orm import Session
from datetime import datetime, date
from typing import Optional, Dict
from app.db.models.vendor import Vendor
from app.db.models.product import Product


class VendorService:
    """
    Service for managing vendor information.
    
    Key features:
    - Learn lead time at vendor level
    - Learn MOQ at product level
    - Apply learned info to future drafts
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_or_create_vendor(
        self,
        store_id: str,
        vendor_name: str
    ) -> Vendor:
        """
        Get existing vendor or create new one.
        
        Args:
            store_id: Store UUID
            vendor_name: Vendor name (e.g., "SupplyCo")
            
        Returns:
            Vendor instance
        """
        if not vendor_name or vendor_name.strip() == "":
            vendor_name = "Unknown Vendor"
        
        # Try to find existing vendor
        vendor = self.db.query(Vendor).filter(
            Vendor.store_id == store_id,
            Vendor.name == vendor_name
        ).first()
        
        if vendor:
            print(f"   ✓ Using existing vendor: {vendor_name}")
            return vendor
        
        # Create new vendor
        vendor = Vendor(
            store_id=store_id,
            name=vendor_name,
            learned_from_drafts=False
        )
        
        self.db.add(vendor)
        self.db.flush()  # Get ID without committing
        
        print(f"   ✨ Created new vendor: {vendor_name}")
        
        return vendor
    
    def learn_lead_time(
        self,
        vendor_id: str,
        lead_time_days: int
    ) -> Dict:
        """
        Learn vendor lead time from draft.
        
        Lead time is VENDOR-LEVEL (same for all products from this vendor).
        
        Args:
            vendor_id: Vendor UUID
            lead_time_days: Lead time in days
            
        Returns:
            Dict with what was learned
        """
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        
        if not vendor:
            return {"error": "Vendor not found"}
        
        old_lead_time = vendor.lead_time_days
        
        if old_lead_time is None:
            # First time learning
            vendor.lead_time_days = lead_time_days
            vendor.learned_from_drafts = True
            message = f"Learned lead time for {vendor.name}: {lead_time_days} days"
            action = "new"
            print(f"   📚 {message}")
        elif old_lead_time != lead_time_days:
            # User changed it - update
            vendor.lead_time_days = lead_time_days
            message = f"Updated lead time for {vendor.name}: {old_lead_time} → {lead_time_days} days"
            action = "updated"
            print(f"   📝 {message}")
        else:
            message = f"Lead time confirmed for {vendor.name}: {lead_time_days} days"
            action = "confirmed"
        
        vendor.updated_at = datetime.utcnow()
        self.db.flush()
        
        return {
            "vendor_id": str(vendor.id),
            "vendor_name": vendor.name,
            "lead_time_days": vendor.lead_time_days,
            "message": message,
            "action": action
        }
    
    def learn_product_moq(
        self,
        product_id: str,
        moq: int
    ) -> Dict:
        """
        Learn MOQ for a specific product.
        
        MOQ is PRODUCT-LEVEL (can differ between products from same vendor).
        
        Args:
            product_id: Product UUID
            moq: Minimum order quantity
            
        Returns:
            Dict with what was learned
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            return {"error": "Product not found"}
        
        old_moq = product.moq
        
        if old_moq is None:
            # First time learning
            product.moq = moq
            message = f"Learned MOQ for {product.title}: {moq} units"
            action = "new"
            print(f"   📚 {message}")
        elif old_moq != moq:
            # User changed it - update
            product.moq = moq
            message = f"Updated MOQ for {product.title}: {old_moq} → {moq} units"
            action = "updated"
            print(f"   📝 {message}")
        else:
            message = f"MOQ confirmed for {product.title}: {moq} units"
            action = "confirmed"
        
        product.updated_at = datetime.utcnow()
        self.db.flush()
        
        return {
            "product_id": str(product.id),
            "product_title": product.title,
            "moq": product.moq,
            "message": message,
            "action": action
        }
    
    def get_vendor_info(self, vendor_id: str) -> Optional[Dict]:
        """
        Get vendor information (lead time only).
        
        Args:
            vendor_id: Vendor UUID
            
        Returns:
            Dict with vendor info or None
        """
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        
        if not vendor:
            return None
        
        # Count products - FIXED: Use vendor_id
        product_count = self.db.query(Product).filter(
            Product.vendor_id == vendor_id  # ✅ FIXED
        ).count()
        
        return {
            "vendor_id": str(vendor.id),
            "vendor_name": vendor.name,
            
            # Operational
            "lead_time_days": vendor.lead_time_days,
            "has_learned_lead_time": vendor.learned_from_drafts,
            "last_order_date": vendor.last_order_date.isoformat() if vendor.last_order_date else None,
            
            # Contact
            "email": vendor.email,
            "phone": vendor.phone,
            "contact_person": vendor.contact_person,
            "full_address": vendor.full_address,
            "has_contact_info": vendor.has_contact_info,
            
            # Stats
            "product_count": product_count
        }
    
    def get_product_moq(self, product_id: str) -> Optional[int]:
        """
        Get learned MOQ for a specific product.
        
        Args:
            product_id: Product UUID
            
        Returns:
            MOQ value or None
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            return None
        
        return product.moq
    
    def get_draft_defaults(self, product_id: str) -> Dict:
        """
        Get default values for draft creation.
        
        Returns both vendor lead time and product MOQ.
        
        Args:
            product_id: Product UUID
            
        Returns:
            Dict with lead_time_days and moq (if learned)
        """
        product = self.db.query(Product).filter(Product.id == product_id).first()
        
        if not product:
            return {
                "lead_time_days": None,
                "moq": None,
                "has_learned_data": False
            }
        
        # Get vendor lead time - FIXED: Use relationship
        vendor = product.vendor  # ✅ Use the relationship
        lead_time = vendor.lead_time_days if vendor else None
        moq = product.moq
        
        has_learned_data = lead_time is not None or moq is not None
        
        if has_learned_data:
            print(f"   📚 Using learned data:")
            if lead_time:
                print(f"      Vendor lead time: {lead_time} days")
            if moq:
                print(f"      Product MOQ: {moq} units")
        
        return {
            "lead_time_days": lead_time,
            "moq": moq,
            "has_learned_data": has_learned_data,
            "vendor_name": vendor.name if vendor else None
        }
    
    def record_order(self, vendor_id: str):
        """
        Record that an order was placed with this vendor.
        
        Call this when user marks draft as "completed".
        
        Args:
            vendor_id: Vendor UUID
        """
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        
        if vendor:
            vendor.last_order_date = date.today()
            self.db.flush()
            print(f"   📅 Recorded order date for {vendor.name}")
    
    def get_all_vendors(self, store_id: str) -> list:
        """
        Get all vendors for a store with complete information.
        
        Args:
            store_id: Store UUID
            
        Returns:
            List of vendor dicts with all fields
        """
        vendors = self.db.query(Vendor).filter(
            Vendor.store_id == store_id
        ).order_by(Vendor.name).all()
        
        vendor_list = []
        
        for vendor in vendors:
            # Count products from this vendor
            product_count = self.db.query(Product).filter(
                Product.store_id == store_id,
                Product.vendor_id == vendor.id
            ).count()
            
            vendor_list.append({
                "vendor_id": str(vendor.id),
                "vendor_name": vendor.name,
                
                # Operational data
                "lead_time_days": vendor.lead_time_days,
                "has_learned_lead_time": vendor.lead_time_days is not None,
                "last_order_date": vendor.last_order_date.isoformat() if vendor.last_order_date else None,
                
                # Contact info (nullable fields)
                "email": vendor.email,
                "phone": vendor.phone,
                "contact_person": vendor.contact_person,
                "full_address": vendor.full_address,
                "has_contact_info": vendor.has_contact_info,
                
                # Stats
                "product_count": product_count
            })
        
        return vendor_list
    
    def get_vendor_products(self, vendor_id: str) -> list:
        """
        Get all products from a specific vendor with their MOQs.
        
        Args:
            vendor_id: Vendor UUID
            
        Returns:
            List of products with MOQ info
        """
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        
        if not vendor:
            return []
        
        # FIXED: Use vendor_id
        products = self.db.query(Product).filter(
            Product.vendor_id == vendor_id  # ✅ FIXED: Use vendor_id
        ).all()
        
        return [
            {
                "product_id": str(p.id),
                "title": p.title,
                "sku": p.sku,
                "current_stock": p.current_stock,
                "moq": p.moq,
                "has_learned_moq": p.moq is not None,
                "risk_level": p.risk_level
            }
            for p in products
        ]
    
    def suggest_reorder_timing(
        self,
        vendor_id: str,
        days_left: float
    ) -> Dict:
        """
        Suggest when to place order based on vendor lead time.
        
        Args:
            vendor_id: Vendor UUID
            days_left: Days until stockout
            
        Returns:
            Dict with timing recommendation
        """
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        
        if not vendor or not vendor.lead_time_days:
            return {
                "should_order_now": days_left <= 7,
                "reason": "No lead time data available - using 7-day default buffer",
                "urgency": "🟡 Unknown"
            }
        
        lead_time = vendor.lead_time_days
        buffer_days = 7  # Extra safety buffer
        reorder_point = lead_time + buffer_days
        
        should_order = days_left <= reorder_point
        
        if should_order:
            if days_left < lead_time:
                urgency = "🔴 URGENT"
                reason = f"Stock will run out in {days_left:.0f} days, but delivery takes {lead_time} days! Order immediately."
            else:
                urgency = "🟡 Soon"
                reason = f"Order now to receive in time (lead time: {lead_time} days + {buffer_days} day buffer)"
        else:
            urgency = "🟢 Not yet"
            days_until_order = days_left - reorder_point
            reason = f"Can wait {days_until_order:.0f} more days before ordering"
        
        return {
            "should_order_now": should_order,
            "urgency": urgency,
            "reason": reason,
            "lead_time_days": lead_time,
            "reorder_point_days": reorder_point,
            "days_left": days_left
        }

    def update_contact_info(self, vendor_id: str, contact_data: dict) -> bool:
        """Update vendor contact information."""
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        
        if not vendor:
            return False
        
        # Update only provided fields
        for key, value in contact_data.items():
            if value is not None:
                setattr(vendor, key, value)
        
        vendor.updated_at = datetime.utcnow()
        return True