"""
app/services/auto_draft_service.py
Auto-Draft Service.
Automatically generates vendor drafts after sync.
"""

from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.db.models.product import Product
from app.db.models.vendor_drafts import VendorDraft
from app.db.models.vendor_draft_items import VendorDraftItem
from app.db.models.vendor import Vendor
from datetime import datetime, timedelta
import uuid
from collections import defaultdict
from app.config import settings


class AutoDraftService:
    """
    Automatically generate vendor drafts after sync.
    
    Core Logic:
    1. Find HIGH risk products (≤7 days left)
    2. Group by vendor
    3. Add MEDIUM risk products from same vendor (7-14 days)
    4. Create/replace vendor drafts
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def generate_vendor_drafts(self, store_id: str):  # ← REMOVED async
        """
        Main orchestrator: Create vendor drafts after sync.
        
        Args:
            store_id: Store UUID
        """
        print(f"🚀 Starting auto-draft generation for store {store_id}")
        
        # Step 1: Get high-risk products
        high_risk_products = self._get_high_risk_products(store_id)  # ← REMOVED await
        
        if not high_risk_products:
            print("✅ No high-risk products found. No drafts created.")
            return
        
        print(f"📊 Found {len(high_risk_products)} high-risk products")
        
        # Step 2: Group by vendor
        vendor_groups = self._group_by_vendor(high_risk_products)
        
        # Step 3: For each vendor, create/update draft
        drafts_created = 0
        
        for vendor_id, high_risk_items in vendor_groups.items():
            
            # Get vendor details
            vendor = self._get_vendor(vendor_id)  # ← REMOVED await
            if not vendor:
                print(f"⚠️ Vendor {vendor_id} not found, skipping...")
                continue
            
            # Add medium risk products from same vendor
            medium_risk_items = self._get_medium_risk_products(  # ← REMOVED await
                store_id, vendor_id
            )
            
            all_items = high_risk_items + medium_risk_items
            
            print(f"📦 Vendor '{vendor.name}': {len(high_risk_items)} HIGH, {len(medium_risk_items)} MEDIUM")
            
            # Step 4: Check if draft already exists (overlap handling)
            existing_draft = self._get_existing_draft(store_id, vendor_id)  # ← REMOVED await
            
            if existing_draft:
                self._delete_draft(existing_draft.id)  # ← REMOVED await
                print(f"🔄 Replaced old draft for vendor '{vendor.name}'")
            
            # Step 5: Create new draft
            draft = self._create_vendor_draft(  # ← REMOVED await
                store_id=store_id,
                vendor=vendor,
                items=all_items
            )
            
            drafts_created += 1
            print(f"✅ Created draft {draft.id} for vendor '{vendor.name}' ({len(all_items)} products)")
        
        print(f"🎉 Auto-draft generation complete! Created {drafts_created} drafts.")
    
    def _get_high_risk_products(self, store_id: str) -> List[Product]:  # ← REMOVED async
        """
        Fetch products with ≤7 days remaining stock (HIGH risk).
        """
        products = self.db.query(Product).filter(
            and_(
                Product.store_id == store_id,
                Product.days_left <= 7,
                Product.days_left > 0,  # Exclude out-of-stock
                Product.risk_level == "High"
            )
        ).order_by(Product.days_left.asc()).all()
        
        return products
    
    def _get_medium_risk_products(  # ← REMOVED async
        self, 
        store_id: str, 
        vendor_id: str
    ) -> List[Product]:
        """
        Fetch medium-risk products (7-14 days) from same vendor.
        These are "smart to order" items.
        """
        products = self.db.query(Product).filter(
            and_(
                Product.store_id == store_id,
                Product.vendor_id == vendor_id,
                Product.days_left > 7,
                Product.days_left <= 14,
                Product.risk_level == "Medium"
            )
        ).order_by(Product.days_left.asc()).all()
        
        return products
    
    def _group_by_vendor(self, products: List[Product]) -> Dict[str, List[Product]]:
        """
        Group products by vendor_id.
        
        Returns:
            Dict of {vendor_id: [products]}
        """
        groups = defaultdict(list)
        for product in products:
            if product.vendor_id:  # Only include products with vendor
                groups[str(product.vendor_id)].append(product)
        return dict(groups)
    
    def _get_vendor(self, vendor_id: str) -> Optional[Vendor]:  # ← REMOVED async
        """
        Fetch vendor details.
        """
        vendor = self.db.query(Vendor).filter(Vendor.id == vendor_id).first()
        return vendor
    
    def _get_existing_draft(  # ← REMOVED async
        self, 
        store_id: str, 
        vendor_id: str
    ) -> Optional[VendorDraft]:
        """
        Check if a draft already exists for this vendor.
        """
        draft = self.db.query(VendorDraft).filter(
            and_(
                VendorDraft.store_id == store_id,
                VendorDraft.vendor_id == vendor_id,
                VendorDraft.status == "draft"
            )
        ).first()
        
        return draft
    
    def _delete_draft(self, draft_id: str):  # ← REMOVED async
        """
        Delete old draft and its items (overlap handling).
        """
        # Delete draft items first
        self.db.query(VendorDraftItem).filter(
            VendorDraftItem.vendor_draft_id == draft_id
        ).delete()
        
        # Delete draft
        self.db.query(VendorDraft).filter(VendorDraft.id == draft_id).delete()
        
        self.db.commit()
    
    def _create_vendor_draft( 
        self,
        store_id: str,
        vendor: Vendor,
        items: List[Product]
    ) -> VendorDraft:
        """
        Create a new vendor draft with products.
        """
        draft_id = str(uuid.uuid4())
        
        # Calculate totals
        total_products = len(items)
        total_quantity = sum(self._calculate_suggested_qty(item, vendor) for item in items)
        estimated_cost = sum(
            self._calculate_suggested_qty(item, vendor) * (item.unit_cost or 0)
            for item in items
        )
        
        # Create draft
        draft = VendorDraft(
            id=draft_id,
            store_id=store_id,
            vendor_id=vendor.id,
            status="draft",
            total_products=total_products,
            total_quantity=total_quantity,
            estimated_cost=estimated_cost,
            vendor_lead_time_days=vendor.lead_time_days,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(days=settings.DRAFT_EXPIRATION_DAYS)
        )
        
        self.db.add(draft)
        
        # Create draft items
        for item in items:
            suggested_qty = self._calculate_suggested_qty(item, vendor)
            
            draft_item = VendorDraftItem(
                id=str(uuid.uuid4()),
                vendor_draft_id=draft_id,
                product_id=item.id,
                suggested_qty=suggested_qty,
                current_stock=item.current_stock,
                risk_level=item.risk_level,
                days_left=item.days_left,  # ← ADD THIS LINE
                daily_sales=item.daily_avg,
                moq=item.moq,  # ← ADD THIS LINE
                unit_price=item.unit_cost,  # ← ADD THIS LINE
                total_price=suggested_qty * (item.unit_cost or 0),  # ← ADD THIS LINE
                ai_reasoning=self._generate_ai_reasoning(item)
            )
            
            self.db.add(draft_item)
        
        self.db.commit()
        self.db.refresh(draft)
        
        return draft
    
    def _calculate_suggested_qty(self, product: Product, vendor: Vendor) -> int:
        """
        Calculate suggested reorder quantity using AI formula.
        
        Formula from design doc:
        suggested_qty = (base_sales × trend × seasonal × coverage) 
                    + (base_sales × safety_days) 
                    - current_stock
        """
        # Base calculation
        daily_avg = product.daily_avg or 0
        
        if daily_avg == 0:
            return 0
        
        trend_factor = product.trend_factor or 1.0
        seasonal_factor = product.seasonal_factor or 1.0
        
        # Safety stock based on volatility (use config)
        volatility = product.volatility or 0.3
        
        # ← USE CONFIG VALUES
        if volatility < settings.VOLATILITY_THRESHOLD_LOW:
            safety_days = settings.SAFETY_DAYS_STABLE
        elif volatility < settings.VOLATILITY_THRESHOLD_HIGH:
            safety_days = settings.SAFETY_DAYS_MODERATE
        else:
            safety_days = settings.SAFETY_DAYS_VOLATILE
        
        # Target coverage (use config)
        target_coverage = settings.DEFAULT_COVERAGE_DAYS  # ← FROM CONFIG
        
        # Final calculation
        suggested_qty = (
            daily_avg * 
            trend_factor * 
            seasonal_factor * 
            target_coverage
        ) + (daily_avg * safety_days) - product.current_stock
        
        # Apply vendor MOQ if exists
        if product.moq:
            suggested_qty = self._round_to_moq(suggested_qty, product.moq)
        else:
            # Round to nearest 5 or 10
            suggested_qty = self._round_to_nearest(suggested_qty, 5)
        
        return max(0, int(suggested_qty))  # Never negative
    
    def _round_to_moq(self, qty: float, moq: int) -> int:
        """Round up to nearest MOQ multiple."""
        import math
        if moq <= 0:
            return int(qty)
        return math.ceil(qty / moq) * moq
    
    def _round_to_nearest(self, qty: float, nearest: int) -> int:
        """Round to nearest 5 or 10."""
        import math
        return math.ceil(qty / nearest) * nearest
    
    def _generate_ai_reasoning(self, product: Product) -> Dict:
        """
        Generate AI reasoning for suggested quantity.
        This will be displayed in chat panel.
        """
        return {
            "base_sales": float(product.daily_avg or 0),
            "trend_factor": float(product.trend_factor or 1.0),
            "seasonal_factor": float(product.seasonal_factor or 1.0),
            "volatility": float(product.volatility or 0),
            "current_stock": product.current_stock,
            "days_left": float(product.days_left or 0),
            "risk_level": product.risk_level,
            "explanation": (
                f"Based on {product.daily_avg:.1f} daily sales, "
                f"{'increasing' if (product.trend_factor or 1.0) > 1.0 else 'stable'} trend, "
                f"and {'high' if (product.volatility or 0) > 0.5 else 'moderate'} volatility."
            )
        }