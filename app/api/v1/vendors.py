"""
Vendor API endpoints.
Manage vendors and view learned information.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.db.session import get_db
from app.services.vendor.vendor_service import VendorService
from pydantic import BaseModel, Field

router = APIRouter(prefix="/vendors", tags=["vendors"])


class VendorUpdate(BaseModel):
    """Request body for updating vendor lead time."""
    lead_time_days: int = Field(..., ge=1, le=365, description="Vendor lead time in days")


class VendorResponse(BaseModel):
    """Vendor information response."""
    vendor_id: str
    vendor_name: str
    lead_time_days: Optional[int]
    has_learned_lead_time: bool
    product_count: int
    last_order_date: Optional[str]


@router.get("", response_model=list[VendorResponse])
async def list_vendors(
    store_id: str = Query(..., description="Store UUID"),
    db: Session = Depends(get_db)
):
    """
    Get all vendors for a store.
    
    Shows which vendors have learned data (lead time).
    
    Query Params:
        store_id: Store UUID
        
    Returns:
        List of vendors with learned information
    """
    vendor_service = VendorService(db)
    vendors = vendor_service.get_all_vendors(store_id)
    
    return vendors


@router.get("/{vendor_id}")
async def get_vendor(
    vendor_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed vendor information.
    
    Path Params:
        vendor_id: Vendor UUID
        
    Returns:
        Vendor details with learned data
    """
    vendor_service = VendorService(db)
    vendor_info = vendor_service.get_vendor_info(vendor_id)
    
    if not vendor_info:
        raise HTTPException(
            status_code=404,
            detail=f"Vendor {vendor_id} not found"
        )
    
    return vendor_info


@router.put("/{vendor_id}")
async def update_vendor(
    vendor_id: str,
    updates: VendorUpdate,
    db: Session = Depends(get_db)
):
    """
    Manually update vendor lead time.
    
    Use this to set/update lead time for a vendor.
    
    Path Params:
        vendor_id: Vendor UUID
        
    Body:
        lead_time_days: Lead time in days
        
    Returns:
        Updated vendor info
    """
    vendor_service = VendorService(db)
    
    learned = vendor_service.learn_lead_time(
        vendor_id=vendor_id,
        lead_time_days=updates.lead_time_days
    )
    
    if 'error' in learned:
        raise HTTPException(
            status_code=404,
            detail=learned['error']
        )
    
    db.commit()
    
    return {
        "success": True,
        "message": learned['message'],
        "vendor": learned
    }


@router.get("/{vendor_id}/products")
async def get_vendor_products(
    vendor_id: str,
    db: Session = Depends(get_db)
):
    """
    Get all products from a specific vendor with their MOQs.
    
    Shows which products have learned MOQ data.
    
    Path Params:
        vendor_id: Vendor UUID
        
    Returns:
        List of products with MOQ information
    """
    vendor_service = VendorService(db)
    products = vendor_service.get_vendor_products(vendor_id)
    
    return {
        "products": products,
        "total": len(products)
    }


@router.get("/{vendor_id}/reorder-timing")
async def get_reorder_timing(
    vendor_id: str,
    days_left: float = Query(..., description="Days until stockout"),
    db: Session = Depends(get_db)
):
    """
    Get reorder timing recommendation based on vendor lead time.
    
    Tells you when to place order based on:
    - Vendor lead time
    - Days until stockout
    - Safety buffer
    
    Path Params:
        vendor_id: Vendor UUID
        
    Query Params:
        days_left: Days until product stocks out
        
    Returns:
        Recommendation on when to order
    """
    vendor_service = VendorService(db)
    
    recommendation = vendor_service.suggest_reorder_timing(
        vendor_id=vendor_id,
        days_left=days_left
    )
    
    return recommendation


@router.get("/by-product/{product_id}")
async def get_vendor_by_product(
    product_id: str,
    db: Session = Depends(get_db)
):
    """
    Get vendor information for a specific product.
    
    Useful when creating drafts - check if vendor has learned data.
    
    Path Params:
        product_id: Product UUID
        
    Returns:
        Vendor info or 404 if product has no vendor
    """
    vendor_service = VendorService(db)
    
    # Get product
    from app.db.models.product import Product
    product = db.query(Product).filter(Product.id == product_id).first()
    
    if not product or not product.vendor:
        raise HTTPException(
            status_code=404,
            detail="Product has no vendor"
        )
    
    # Get vendor
    from app.db.models.vendor import Vendor
    vendor = db.query(Vendor).filter(
        Vendor.store_id == product.store_id,
        Vendor.name == product.vendor
    ).first()
    
    if not vendor:
        raise HTTPException(
            status_code=404,
            detail="Vendor not found"
        )
    
    vendor_info = vendor_service.get_vendor_info(str(vendor.id))
    
    # Add product MOQ
    vendor_info['product_moq'] = product.moq
    vendor_info['has_learned_moq'] = product.moq is not None
    
    return vendor_info