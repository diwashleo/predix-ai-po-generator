"""
app/models/product.py
Product-related Pydantic models.
Define the structure of product data in API requests/responses.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, List, Literal, Dict, Any
from datetime import datetime


class SalesData(BaseModel):
    """
    Sales analytics data structure.
    """
    last_30_days: List[int] = Field(
        description="Array of daily sales for last 30 days"
    )
    daily_avg: float = Field(
        description="Average daily sales (weighted)"
    )
    last_7_avg: Optional[float] = Field(
        None,
        description="Average for last 7 days"
    )
    volatility: Optional[float] = Field(
        None,
        description="Sales volatility (coefficient of variation)"
    )
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "last_30_days": [3, 2, 4, 3, 2, 3, 4, 5, 4, 6],
                "daily_avg": 3.2,
                "last_7_avg": 4.1,
                "volatility": 0.42
            }
        }
    )


class AIClassification(BaseModel):
    """
    AI product classification structure.
    """
    category: str = Field(
        description="Product category (Apparel, Electronics, etc.)"
    )
    subcategory: Optional[str] = Field(
        None,
        description="More specific category"
    )
    seasonality: Literal["Seasonal", "Evergreen"] = Field(
        description="Whether product is seasonal or year-round"
    )
    peak_months: List[int] = Field(
        description="Peak selling months (1-12), empty if evergreen"
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Classification confidence (0-1)"
    )
    reasoning: Optional[str] = Field(
        None,
        description="Brief explanation of classification"
    )
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "category": "Apparel",
                "subcategory": "Outerwear",
                "seasonality": "Seasonal",
                "peak_months": [10, 11, 12, 1, 2],
                "confidence": 0.95,
                "reasoning": "Winter jacket peaks in cold months"
            }
        }
    )


class ProductBase(BaseModel):
    """
    Base product fields (common to all product models).
    """
    sku: str = Field(description="Product SKU")
    title: str = Field(description="Product name")
    vendor: str = Field(description="Vendor/supplier name")
    current_stock: int = Field(ge=0, description="Current inventory units")


class ProductResponse(ProductBase):
    """
    Product response for list endpoints.
    Includes risk analysis and pricing information.
    """
    id: str = Field(description="Product UUID")
    daily_avg: float = Field(description="Average daily sales")
    days_left: float = Field(description="Days until stockout")
    risk_level: Literal["High", "Medium", "Safe"] = Field(
        description="Risk classification"
    )
    low_confidence: bool = Field(
        description="Whether prediction confidence is low"
    )
    
    # NEW: Pricing fields 💰
    selling_price: Optional[float] = Field(None, description="Selling price to customer")
    unit_cost: Optional[float] = Field(None, description="Cost from vendor")
    currency: str = Field(default="USD", description="Currency code")
    
    # NEW: Calculated financial metrics 📊
    profit_margin: Optional[float] = Field(None, description="Profit margin percentage")
    profit_per_unit: Optional[float] = Field(None, description="Profit per unit")
    inventory_value_cost: Optional[float] = Field(None, description="Inventory value at cost")
    inventory_value_retail: Optional[float] = Field(None, description="Inventory value at retail")
    potential_profit: Optional[float] = Field(None, description="Potential profit if all sells")

    @field_validator("vendor", mode="before")
    @classmethod
    def extract_vendor_name(cls, v):
        """Extract vendor name from Vendor object if needed"""
        if hasattr(v, "name"):
            return v.name
        return v  # fallback if already string

    model_config = ConfigDict(
        from_attributes = True,  # Allow SQLAlchemy objects
        json_schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "sku": "WJ-001",
                "title": "Winter Jacket (Large)",
                "vendor": "SupplyCo",
                "current_stock": 23,
                "daily_avg": 3.2,
                "days_left": 7.2,
                "risk_level": "High",
                "low_confidence": False,
                "selling_price": 120.00,
                "unit_cost": 45.00,
                "currency": "USD",
                "profit_margin": 62.5,
                "profit_per_unit": 75.00,
                "inventory_value_cost": 1035.00,
                "inventory_value_retail": 2760.00,
                "potential_profit": 1725.00
            }
        }
    )


class ProductDetail(ProductResponse):
    """
    Detailed product response (single product endpoint).
    Includes full sales data and AI classification.
    """
    sales_data: Optional[SalesData] = Field(
        None,
        description="Sales analytics data"
    )
    ai_classification: Optional[AIClassification] = Field(
        None,
        description="AI product classification"
    )
    created_at: datetime = Field(description="Product creation timestamp")
    last_calculated_at: Optional[datetime] = Field(
        None,
        description="Last risk calculation timestamp"
    )
    
    model_config = ConfigDict(
        from_attributes = True,
        json_schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "sku": "WJ-001",
                "title": "Winter Jacket (Large)",
                "vendor": "SupplyCo",
                "current_stock": 23,
                "daily_avg": 3.2,
                "days_left": 7.2,
                "risk_level": "High",
                "low_confidence": False,
                "selling_price": 120.00,
                "unit_cost": 45.00,
                "currency": "USD",
                "profit_margin": 62.5,
                "profit_per_unit": 75.00,
                "inventory_value_cost": 1035.00,
                "inventory_value_retail": 2760.00,
                "potential_profit": 1725.00,
                "sales_data": {
                    "last_30_days": [3, 2, 4, 3],
                    "daily_avg": 3.2,
                    "last_7_avg": 4.1,
                    "volatility": 0.42
                },
                "ai_classification": {
                    "category": "Apparel",
                    "seasonality": "Seasonal",
                    "peak_months": [10, 11, 12, 1, 2],
                    "confidence": 0.95
                },
                "created_at": "2025-12-20T10:30:00Z",
                "last_calculated_at": "2025-12-21T01:00:00Z"
            }
        }
    )


class ProductListResponse(BaseModel):
    """
    Response for product list endpoint (with pagination).
    """
    products: List[ProductResponse]
    total: int = Field(description="Total number of products")
    page: int = Field(ge=1, description="Current page number")
    limit: int = Field(ge=1, le=100, description="Items per page")
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "products": [
                    {
                        "id": "123e4567-e89b-12d3-a456-426614174000",
                        "sku": "WJ-001",
                        "title": "Winter Jacket (Large)",
                        "vendor": "SupplyCo",
                        "current_stock": 23,
                        "daily_avg": 3.2,
                        "days_left": 7.2,
                        "risk_level": "High",
                        "low_confidence": False,
                        "selling_price": 120.00,
                        "unit_cost": 45.00,
                        "currency": "USD",
                        "profit_margin": 62.5,
                        "inventory_value_cost": 1035.00
                    }
                ],
                "total": 127,
                "page": 1,
                "limit": 50
            }
        }
    )