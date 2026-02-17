"""
app/api/v1/admin/analytics.py
Admin analytics endpoints.
Platform-wide stats and insights.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
from datetime import datetime, timedelta
from pydantic import BaseModel
from app.db.session import get_db
from app.db.models.user import User
from app.db.models.store import Store
from app.db.models.product import Product
from app.db.models.vendor_drafts import VendorDraft
from app.db.models.purchase_orders import PurchaseOrder
from app.db.models.admin import Admin
from app.api.v1.admin.auth import get_current_admin

router = APIRouter(prefix="/analytics", tags=["admin-analytics"])


class PlatformStats(BaseModel):
    """Overall platform statistics."""
    # Users
    total_users: int
    active_users_last_30_days: int
    new_users_last_7_days: int
    
    # Stores
    total_stores: int
    active_stores: int  # Synced in last 7 days
    
    # Products
    total_products: int
    high_risk_products: int
    
    # Activity
    total_drafts: int
    total_purchase_orders: int
    syncs_last_24_hours: int
    
    # Growth
    user_growth_7_days: int
    store_growth_7_days: int


class DailyActivityStats(BaseModel):
    """Daily activity over time."""
    date: str
    new_users: int
    new_stores: int
    syncs: int
    drafts_created: int
    pos_created: int


@router.get("/overview", response_model=PlatformStats)
def get_platform_overview(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get overall platform statistics.
    """
    print(f"📊 Admin {admin.email} viewing platform overview")
    
    now = datetime.utcnow()
    last_30_days = now - timedelta(days=30)
    last_7_days = now - timedelta(days=7)
    last_24_hours = now - timedelta(hours=24)
    
    # User stats
    total_users = db.query(func.count(User.id)).scalar()
    
    active_users_30d = db.query(func.count(User.id)).filter(
        User.last_login_at >= last_30_days
    ).scalar()
    
    new_users_7d = db.query(func.count(User.id)).filter(
        User.created_at >= last_7_days
    ).scalar()
    
    # Store stats
    total_stores = db.query(func.count(Store.id)).scalar()
    
    active_stores = db.query(func.count(Store.id)).filter(
        Store.last_sync_at >= last_7_days
    ).scalar()
    
    # Product stats
    total_products = db.query(func.count(Product.id)).scalar()
    
    high_risk_products = db.query(func.count(Product.id)).filter(
        Product.risk_level == "High"
    ).scalar()
    
    # Activity stats
    total_drafts = db.query(func.count(VendorDraft.id)).scalar()
    total_pos = db.query(func.count(PurchaseOrder.id)).scalar()
    
    syncs_24h = db.query(func.count(Store.id)).filter(
        Store.last_sync_at >= last_24_hours
    ).scalar()
    
    # Growth (compare to previous period)
    prev_7_days_start = now - timedelta(days=14)
    prev_7_days_end = now - timedelta(days=7)
    
    users_prev_7d = db.query(func.count(User.id)).filter(
        User.created_at >= prev_7_days_start,
        User.created_at < prev_7_days_end
    ).scalar()
    
    user_growth = new_users_7d - users_prev_7d
    
    new_stores_7d = db.query(func.count(Store.id)).filter(
        Store.created_at >= last_7_days
    ).scalar()
    
    stores_prev_7d = db.query(func.count(Store.id)).filter(
        Store.created_at >= prev_7_days_start,
        Store.created_at < prev_7_days_end
    ).scalar()
    
    store_growth = new_stores_7d - stores_prev_7d
    
    return PlatformStats(
        total_users=total_users,
        active_users_last_30_days=active_users_30d,
        new_users_last_7_days=new_users_7d,
        total_stores=total_stores,
        active_stores=active_stores,
        total_products=total_products,
        high_risk_products=high_risk_products,
        total_drafts=total_drafts,
        total_purchase_orders=total_pos,
        syncs_last_24_hours=syncs_24h,
        user_growth_7_days=user_growth,
        store_growth_7_days=store_growth
    )


@router.get("/activity", response_model=list[DailyActivityStats])
def get_daily_activity(
    days: int = Query(30, ge=1, le=90, description="Number of days to fetch"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get daily activity stats over time.
    """
    stats = []
    
    for i in range(days):
        date = datetime.utcnow().date() - timedelta(days=i)
        date_start = datetime.combine(date, datetime.min.time())
        date_end = datetime.combine(date, datetime.max.time())
        
        # Count activities for this day
        new_users = db.query(func.count(User.id)).filter(
            User.created_at >= date_start,
            User.created_at <= date_end
        ).scalar()
        
        new_stores = db.query(func.count(Store.id)).filter(
            Store.created_at >= date_start,
            Store.created_at <= date_end
        ).scalar()
        
        syncs = db.query(func.count(Store.id)).filter(
            Store.last_sync_at >= date_start,
            Store.last_sync_at <= date_end
        ).scalar()
        
        drafts = db.query(func.count(VendorDraft.id)).filter(
            VendorDraft.created_at >= date_start,
            VendorDraft.created_at <= date_end
        ).scalar()
        
        pos = db.query(func.count(PurchaseOrder.id)).filter(
            PurchaseOrder.created_at >= date_start,
            PurchaseOrder.created_at <= date_end
        ).scalar()
        
        stats.append(DailyActivityStats(
            date=date.isoformat(),
            new_users=new_users,
            new_stores=new_stores,
            syncs=syncs,
            drafts_created=drafts,
            pos_created=pos
        ))
    
    # Reverse to show oldest first
    return list(reversed(stats))