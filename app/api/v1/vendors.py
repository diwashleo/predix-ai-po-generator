"""
app/api/v1/vendors.py
Vendor API endpoints.
Manage vendors, contact info, and learned operational data.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.db.session import get_db
from app.services.vendor.vendor_service import VendorService
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from app.db.models.store import Store
from app.db.models.user import User
from app.db.models.vendor import Vendor
from app.api.dependencies.auth import get_current_user

router = APIRouter(prefix="/vendors", tags=["vendors"])


class VendorUpdate(BaseModel):
    """Update vendor operational data."""
    lead_time_days: Optional[int] = Field(None, ge=1, le=365)


class VendorContactUpdate(BaseModel):
    """Update vendor contact information."""
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=50)
    contact_person: Optional[str] = Field(None, max_length=255)
    address_line1: Optional[str] = Field(None, max_length=255)
    address_line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None


class VendorResponse(BaseModel):
    """Complete vendor information."""
    vendor_id: str
    vendor_name: str
    
    # Operational data
    lead_time_days: Optional[int]
    has_learned_lead_time: bool
    last_order_date: Optional[str]
    
    # Contact info - MAKE THESE OPTIONAL!
    email: Optional[str] = None
    phone: Optional[str] = None
    contact_person: Optional[str] = None
    full_address: Optional[str] = None
    has_contact_info: bool
    
    # Stats
    product_count: int
    
    model_config = ConfigDict(from_attributes=True)


@router.get("", response_model=list[VendorResponse])
async def list_vendors(
    store_id: str = Query(..., description="Store UUID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all vendors for a store with complete information."""

    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Store not found or you don't have permission."
        )

    vendor_service = VendorService(db)
    vendors = vendor_service.get_all_vendors(store_id)
    return vendors


@router.get("/{vendor_id}", response_model=VendorResponse)
async def get_vendor(
    vendor_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get detailed vendor information (operational + contact)."""

    # First, get the vendor to find its store_id
    vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    
    if not vendor:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")

    # SECURITY CHECK - verify user owns this vendor's store
    store = db.query(Store).filter(
        Store.id == vendor.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to access this vendor."
        )

    vendor_service = VendorService(db)
    vendor_info = vendor_service.get_vendor_info(vendor_id)
    
    if not vendor_info:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")
    
    return vendor_info


@router.put("/{vendor_id}/operational")
async def update_vendor_operational(
    vendor_id: str,
    updates: VendorUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update vendor operational data (lead time)."""

    # First, get the vendor to find its store_id
    vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    
    if not vendor:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")

    # SECURITY CHECK - verify user owns this vendor's store
    store = db.query(Store).filter(
        Store.id == vendor.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to update this vendor."
        )

    vendor_service = VendorService(db)
    
    if updates.lead_time_days is not None:
        result = vendor_service.learn_lead_time(
            vendor_id=vendor_id,
            lead_time_days=updates.lead_time_days
        )
        
        if 'error' in result:
            raise HTTPException(status_code=404, detail=result['error'])
    
    db.commit()
    return {"success": True, "message": "Vendor operational data updated"}


@router.put("/{vendor_id}/contact")
async def update_vendor_contact(
    vendor_id: str,
    contact: VendorContactUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update vendor contact information.
    Used when sending first PO via email.
    """

    # First, get the vendor to find its store_id
    vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    
    if not vendor:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")

    # SECURITY CHECK - verify user owns this vendor's store
    store = db.query(Store).filter(
        Store.id == vendor.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to update this vendor."
        )

    vendor_service = VendorService(db)
    
    updated = vendor_service.update_contact_info(
        vendor_id=vendor_id,
        contact_data=contact.dict(exclude_unset=True)
    )
    
    if not updated:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")
    
    db.commit()
    return {"success": True, "message": "Vendor contact info updated"}


@router.get("/{vendor_id}/products")
async def get_vendor_products(
    vendor_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all products from a specific vendor."""

    # First, get the vendor to find its store_id
    vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
    
    if not vendor:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")

    # SECURITY CHECK - verify user owns this vendor's store
    store = db.query(Store).filter(
        Store.id == vendor.store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to access this vendor's products."
        )

    vendor_service = VendorService(db)
    products = vendor_service.get_vendor_products(vendor_id)
    
    return {"products": products, "total": len(products)}