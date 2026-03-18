"""
app/services/dashboard_service.py
Dashboard Summary Service.
Calculates aggregate metrics for the dashboard view.
"""

from typing import Dict
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.db.models.product import Product
from app.db.models.vendor import Vendor
from app.db.models.vendor_drafts import VendorDraft
from app.db.models.store import Store


class DashboardService:
    """Service for calculating dashboard summary metrics."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_summary(self, store_id: str) -> Dict:
        """
        Calculate dashboard summary metrics for a store.
        
        Includes:
        - Product counts by risk level
        - Revenue at risk (estimated lost sales from high-risk products)
        - Active draft count
        - Last sync timestamp
        
        Args:
            store_id: Store UUID
            
        Returns:
            Dashboard summary dict
        """
        # Get all products for this store
        products = self.db.query(Product).filter(
            Product.store_id == store_id
        ).all()
        
        total = len(products)
        high_risk = 0
        medium_risk = 0
        safe = 0
        revenue_at_risk = 0.0
        
        # Build a vendor lead time lookup: vendor_name → lead_time_days
        vendors = self.db.query(Vendor).filter(
            Vendor.store_id == store_id
        ).all()
        
        vendor_lead_times = {}
        for v in vendors:
            vendor_lead_times[v.name] = v.lead_time_days or 14  # default 14 days
        
        for product in products:
            risk = (product.risk_level or "").strip()
            
            if risk == "High":
                high_risk += 1
                # Calculate revenue at risk for this product
                revenue_at_risk += self._calculate_product_revenue_at_risk(
                    product, vendor_lead_times
                )
            elif risk == "Medium":
                medium_risk += 1
            else:
                safe += 1
        
        # Count active drafts
        active_drafts = self.db.query(func.count(VendorDraft.id)).filter(
            VendorDraft.store_id == store_id,
            VendorDraft.status == "draft"
        ).scalar() or 0
        
        # Get last sync time
        store = self.db.query(Store).filter(Store.id == store_id).first()
        last_sync_at = store.last_sync_at.isoformat() if store and store.last_sync_at else None
        
        return {
            "total_products": total,
            "high_risk_count": high_risk,
            "medium_risk_count": medium_risk,
            "safe_count": safe,
            "revenue_at_risk": round(revenue_at_risk, 2),
            "active_drafts": active_drafts,
            "last_sync_at": last_sync_at
        }
    
    def _calculate_product_revenue_at_risk(
        self, 
        product: Product, 
        vendor_lead_times: Dict[str, int]
    ) -> float:
        """
        Calculate estimated revenue loss for a single high-risk product.
        
        Logic:
        - Get vendor lead time (how long until new stock arrives)
        - If days_of_stock_left < lead_time, there will be a gap
        - Gap = lead_time - days_of_stock_left (days with zero stock)
        - Lost revenue = gap_days × daily_sales_avg × selling_price
        
        Example:
        - Product has 3 days of stock left
        - Vendor lead time is 14 days
        - Gap = 14 - 3 = 11 days without stock
        - Daily sales = 4 units/day × $25 = $100/day
        - Revenue at risk = 11 × $100 = $1,100
        
        Args:
            product: Product model instance
            vendor_lead_times: Dict mapping vendor name to lead time days
            
        Returns:
            Estimated revenue loss (float)
        """
        # Handle different possible column names across model versions
        # Cast everything to float to avoid Decimal * float errors
        daily_sales = float(getattr(product, 'daily_sales_avg', None) or getattr(product, 'daily_avg', None) or 0)
        selling_price = float(getattr(product, 'selling_price', None) or 0)
        days_left = float(getattr(product, 'days_of_stock_left', None) or getattr(product, 'days_left', None) or 0)
        
        # Skip if no sales data or no price
        if daily_sales <= 0 or selling_price <= 0:
            return 0.0
        
        # Get vendor lead time
        vendor_name = product.vendor or ""
        lead_time = vendor_lead_times.get(vendor_name, 14)  # default 14 days
        
        # Calculate gap: days without stock if we order right now
        gap_days = lead_time - days_left
        
        # Only count positive gaps (product will actually stock out)
        if gap_days <= 0:
            return 0.0
        
        # Cap gap at lead_time (can't lose more than the full lead time period)
        gap_days = min(gap_days, lead_time)
        
        # Revenue at risk = gap × daily_sales × price
        lost_revenue = gap_days * daily_sales * selling_price
        
        return lost_revenue