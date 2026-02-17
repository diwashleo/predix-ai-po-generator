"""
app/api/v1/admin/users.py
Admin endpoints for managing users.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel, EmailStr
from app.db.session import get_db
from app.db.models.user import User
from app.db.models.store import Store
from app.db.models.admin import Admin
from app.api.v1.admin.auth import get_current_admin, require_super_admin

router = APIRouter(prefix="/users", tags=["admin-users"])


class UserListResponse(BaseModel):
    """User in list view."""
    id: str
    email: str
    full_name: Optional[str]
    # Remove auth_provider if it doesn't exist in your User model
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime]
    
    # Stats
    store_count: int
    total_products: int
    last_sync_at: Optional[datetime]


class UserDetailResponse(BaseModel):
    """Detailed user view."""
    id: str
    email: str
    full_name: Optional[str]
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime]
    
    # Stores
    stores: List[dict]
    
    # Stats
    total_stores: int
    total_products: int
    total_syncs: int


@router.get("", response_model=List[UserListResponse])
def list_users(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    search: Optional[str] = Query(None, description="Search by email or name"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get all users with pagination and filters.
    
    Returns user list with basic stats.
    """
    print(f"📊 Admin {admin.email} listing users")
    
    # Build query
    query = db.query(User)
    
    # Apply filters
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (User.email.ilike(search_term)) | 
            (User.full_name.ilike(search_term))
        )
    
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    # Order by most recent
    query = query.order_by(desc(User.created_at))
    
    # Pagination
    offset = (page - 1) * limit
    users = query.offset(offset).limit(limit).all()
    
    # Build response with stats
    result = []
    for user in users:
        # Get store count
        store_count = db.query(func.count(Store.id)).filter(
            Store.user_id == user.id
        ).scalar()
        
        # Get total products across all stores
        from app.db.models.product import Product
        
        total_products = db.query(func.count(Product.id)).select_from(Product).join(
            Store, Product.store_id == Store.id
        ).filter(
            Store.user_id == user.id
        ).scalar() or 0
        
        # Get last sync time
        last_sync = db.query(func.max(Store.last_sync_at)).filter(
            Store.user_id == user.id
        ).scalar()
        
        result.append(UserListResponse(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            is_active=user.is_active,
            created_at=user.created_at,
            last_login_at=user.last_login_at,
            store_count=store_count,
            total_products=total_products,
            last_sync_at=last_sync
        ))
    
    return result


@router.get("/{user_id}", response_model=UserDetailResponse)
def get_user_detail(
    user_id: str,
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get detailed user information including all stores.
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Get all stores
    stores = db.query(Store).filter(Store.user_id == user_id).all()
    
    stores_data = []
    total_products = 0
    
    for store in stores:
        # Count products for this store
        from app.db.models.product import Product
        product_count = db.query(func.count(Product.id)).filter(
            Product.store_id == store.id
        ).scalar()
        
        total_products += product_count
        
        stores_data.append({
            "id": str(store.id),
            "shopify_store_url": store.shopify_store_url,
            "created_at": store.created_at.isoformat(),
            "last_sync_at": store.last_sync_at.isoformat() if store.last_sync_at else None,
            "product_count": product_count
        })
    
    return UserDetailResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
        stores=stores_data,
        total_stores=len(stores),
        total_products=total_products,
        total_syncs=len([s for s in stores if s.last_sync_at])
    )


@router.put("/{user_id}/toggle-active")
def toggle_user_active(
    user_id: str,
    admin: Admin = Depends(require_super_admin),  # Only super admins
    db: Session = Depends(get_db)
):
    """
    Toggle user active status (disable/enable account).
    
    Requires super admin role.
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Toggle
    user.is_active = not user.is_active
    db.commit()
    
    status = "enabled" if user.is_active else "disabled"
    print(f"🔧 Admin {admin.email} {status} user {user.email}")
    
    return {
        "success": True,
        "message": f"User {status}",
        "is_active": user.is_active
    }


@router.delete("/{user_id}")
def delete_user(
    user_id: str,
    admin: Admin = Depends(require_super_admin),  # Only super admins
    db: Session = Depends(get_db)
):
    """
    Delete a user and all associated data.
    
    WARNING: This is permanent and cascades to stores, products, etc.
    Requires super admin role.
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user_email = user.email
    
    # Delete user (cascades to stores, products, etc.)
    db.delete(user)
    db.commit()
    
    print(f"🗑️  Admin {admin.email} deleted user {user_email}")
    
    return {
        "success": True,
        "message": f"User {user_email} deleted"
    }