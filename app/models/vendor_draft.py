"""
app/models/vendor_draft.py
Vendor Draft Pydantic models.
Used for API request/response validation.
"""

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict
from datetime import datetime


class VendorDraftItemDetail(BaseModel):
    """Individual product in a vendor draft."""
    id: str
    product_id: str
    sku: Optional[str] = None
    product_name: str
    suggested_qty: int
    user_edited_qty: Optional[int] = None
    is_user_edited: bool = False
    coverage_days: int = 30
    current_stock: int
    risk_level: str
    daily_sales: float
    unit_price: float = 0
    total_price: float = 0
    ai_reasoning: Dict = Field(default_factory=dict)
    
    model_config = ConfigDict(from_attributes=True)


class VendorDraft(BaseModel):
    """Vendor draft summary (list view)."""
    id: str
    vendor_id: str
    vendor_name: str
    status: str
    total_products: int
    total_quantity: int
    estimated_cost: float
    created_at: datetime
    expires_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "draft-uuid-123",
                "vendor_id": "vendor-uuid-456",
                "vendor_name": "SupplyCo",
                "status": "draft",
                "total_products": 5,
                "total_quantity": 300,
                "estimated_cost": 9000.00,
                "created_at": "2025-01-10T10:30:00Z",
                "expires_at": "2025-01-17T10:30:00Z"
            }
        }
    )


class VendorDraftDetail(BaseModel):
    """Vendor draft with all items (detail view)."""
    id: str
    vendor_id: str
    vendor_name: str
    vendor_lead_time: Optional[int] = None
    vendor_coverage_days: int = 30
    status: str
    total_products: int
    total_quantity: int
    estimated_cost: float
    items: List[VendorDraftItemDetail]
    created_at: datetime
    expires_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "draft-uuid-123",
                "vendor_id": "vendor-uuid-456",
                "vendor_name": "SupplyCo",
                "vendor_lead_time": 14,
                "vendor_coverage_days": 30,
                "status": "draft",
                "total_products": 5,
                "total_quantity": 300,
                "estimated_cost": 9000.00,
                "items": [
                    {
                        "id": "item-uuid-1",
                        "product_id": "prod-uuid-1",
                        "sku": "WJ-001",
                        "product_name": "Winter Jacket",
                        "suggested_qty": 180,
                        "user_edited_qty": None,
                        "is_user_edited": False,
                        "coverage_days": 30,
                        "current_stock": 10,
                        "risk_level": "High",
                        "daily_sales": 4.2,
                        "unit_price": 35.00,
                        "total_price": 6300.00,
                        "ai_reasoning": {
                            "base_sales": 4.2,
                            "trend_factor": 1.15,
                            "seasonal_factor": 2.0
                        }
                    }
                ],
                "created_at": "2025-01-10T10:30:00Z",
                "expires_at": "2025-01-17T10:30:00Z"
            }
        }
    )


class ConvertToPORequest(BaseModel):
    """Request to convert draft to PO."""
    edited_quantities: Optional[Dict[str, int]] = Field(
        None,
        description="Optional quantity overrides {product_id: new_quantity}"
    )
    notes: Optional[str] = Field(
        None,
        max_length=1000,
        description="Optional notes for the PO"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "edited_quantities": {
                    "prod-uuid-1": 200,
                    "prod-uuid-2": 150
                },
                "notes": "Rush order - need by end of month"
            }
        }
    )


class ConvertToPOResponse(BaseModel):
    """Response after converting draft to PO."""
    po_id: str
    po_number: str
    vendor_name: str
    total_items: int
    total_quantity: int
    total_cost: float
    message: str
    
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "po_id": "po-uuid-789",
                "po_number": "PO-2025-001",
                "vendor_name": "SupplyCo",
                "total_items": 5,
                "total_quantity": 300,
                "total_cost": 9000.00,
                "message": "Purchase Order PO-2025-001 created successfully"
            }
        }
    )