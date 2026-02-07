"""
Purchase Order Pydantic models.
"""

from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional, List
from datetime import datetime


class PurchaseOrderItem(BaseModel):
    """Item in a purchase order."""
    product_id: str
    sku: Optional[str] = None
    product_name: str
    quantity: int
    unit_price: float
    total_price: float
    
    model_config = ConfigDict(from_attributes=True)


class PurchaseOrderResponse(BaseModel):
    """PO summary (list view)."""
    id: str
    po_number: str
    vendor_id: str
    vendor_name: str
    status: str
    total_items: int
    total_quantity: int
    total_cost: float
    created_at: datetime
    sent_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "po-uuid-789",
                "po_number": "PO-2025-001",
                "vendor_id": "vendor-uuid-456",
                "vendor_name": "SupplyCo",
                "status": "sent",
                "total_items": 5,
                "total_quantity": 300,
                "total_cost": 9000.00,
                "created_at": "2025-01-10T10:30:00Z",
                "sent_at": "2025-01-10T11:00:00Z",
                "received_at": None
            }
        }
    )


class PurchaseOrderDetailResponse(BaseModel):
    """PO with all items (detail view)."""
    id: str
    po_number: str
    vendor_id: str
    vendor_name: str
    vendor_email: Optional[str] = None
    vendor_address: Optional[str] = None
    status: str
    total_items: int
    total_quantity: int
    total_cost: float
    notes: Optional[str] = None
    items: List[PurchaseOrderItem]
    created_at: datetime
    sent_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    
    model_config = ConfigDict(from_attributes=True)


class SendPOEmailRequest(BaseModel):
    """Request to send PO via email."""
    vendor_email: EmailStr = Field(..., description="Vendor's email address")
    sender_email: EmailStr = Field(..., description="Your store's email address")
    cc_emails: Optional[List[EmailStr]] = Field(None, description="CC email addresses")
    save_contact: bool = Field(True, description="Save vendor email for future use")
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "vendor_email": "orders@supplyco.com",
                "sender_email": "yourstore@example.com",
                "cc_emails": ["manager@example.com"],
                "save_contact": True
            }
        }
    )


class MarkSentRequest(BaseModel):
    """Request to manually mark PO as sent."""
    sent_date: Optional[datetime] = Field(None, description="When it was sent (default: now)")