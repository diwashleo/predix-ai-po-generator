"""
app/api/v1/admin/stores.py
Admin endpoints for managing stores.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
from app.db.session import get_db
from app.db.models.store import Store
from app.db.models.user import User
from app.db.models.product import Product
from app.db.models.admin import Admin
from app.api.v1.admin.auth import get_current_admin, require_super_admin

router = APIRouter(prefix="/stores", tags=["admin-stores"])


class StoreListResponse(BaseModel):
    """Store in list view."""
    id: str
    shopify_store_url: str
    user_email: str
    user_id: str
    
    # Stats
    product_count: int
    high_risk_count: int
    
    # Timestamps
    created_at: datetime
    last_sync_at: Optional[datetime]


class StoreDetailResponse(BaseModel):
    """Detailed store view."""
    id: str
    shopify_store_url: str
    store_location: Optional[dict]
    
    # User
    user: dict
    
    # Stats
    total_products: int
    high_risk_products: int
    medium_risk_products: int
    safe_products: int
    total_drafts: int
    total_pos: int
    
    # Timestamps
    created_at: datetime
    last_sync_at: Optional[datetime]


@router.get("", response_model=List[StoreListResponse])
def list_stores(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search by store name or URL"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get all stores across all users.
    """
    print(f"📊 Admin {admin.email} listing stores")
    
    # Build query
    query = db.query(Store).join(User)
    
    # Apply search
    if search:
        search_term = f"%{search}%"
        query = query.filter(Store.shopify_store_url.ilike(search_term))
    
    # Order by most recent
    query = query.order_by(desc(Store.created_at))
    
    # Pagination
    offset = (page - 1) * limit
    stores = query.offset(offset).limit(limit).all()
    
    # Build response
    result = []
    for store in stores:
        # Product counts
        product_count = db.query(func.count(Product.id)).filter(
            Product.store_id == store.id
        ).scalar()
        
        high_risk_count = db.query(func.count(Product.id)).filter(
            Product.store_id == store.id,
            Product.risk_level == "High"
        ).scalar()
        
        result.append(StoreListResponse(
            id=str(store.id),
            shopify_store_url=store.shopify_store_url,
            user_email=store.user.email,
            user_id=str(store.user_id),
            product_count=product_count,
            high_risk_count=high_risk_count,
            created_at=store.created_at,
            last_sync_at=store.last_sync_at
        ))
    
    return result


@router.get("/{store_id}", response_model=StoreDetailResponse)
def get_store_detail(
    store_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get detailed store information.
    """
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    
    # Product stats
    total_products = db.query(func.count(Product.id)).filter(
        Product.store_id == store_id
    ).scalar()
    
    high_risk = db.query(func.count(Product.id)).filter(
        Product.store_id == store_id,
        Product.risk_level == "High"
    ).scalar()
    
    medium_risk = db.query(func.count(Product.id)).filter(
        Product.store_id == store_id,
        Product.risk_level == "Medium"
    ).scalar()
    
    safe = db.query(func.count(Product.id)).filter(
        Product.store_id == store_id,
        Product.risk_level == "Safe"
    ).scalar()
    
    # Draft and PO counts
    from app.db.models.vendor_drafts import VendorDraft
    from app.db.models.purchase_orders import PurchaseOrder
    
    total_drafts = db.query(func.count(VendorDraft.id)).filter(
        VendorDraft.store_id == store_id
    ).scalar()
    
    total_pos = db.query(func.count(PurchaseOrder.id)).filter(
        PurchaseOrder.store_id == store_id
    ).scalar()
    
    return StoreDetailResponse(
        id=str(store.id),
        shopify_store_url=store.shopify_store_url,
        store_location=store.store_location,
        user={
            "id": str(store.user.id),
            "email": store.user.email,
            "full_name": store.user.full_name
        },
        total_products=total_products,
        high_risk_products=high_risk,
        medium_risk_products=medium_risk,
        safe_products=safe,
        total_drafts=total_drafts,
        total_pos=total_pos,
        created_at=store.created_at,
        last_sync_at=store.last_sync_at
    )


@router.delete("/{store_id}")
def delete_store(
    store_id: str,
    admin: Admin = Depends(require_super_admin),
    db: Session = Depends(get_db)
):
    """
    Delete a store and all associated data.
    
    WARNING: Permanent. Requires super admin.
    """
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    
    store_url = store.shopify_store_url
    
    db.delete(store)
    db.commit()
    
    print(f"🗑️  Admin {admin.email} deleted store {store_url}")
    
    return {
        "success": True,
        "message": f"Store {store_url} deleted"
    }