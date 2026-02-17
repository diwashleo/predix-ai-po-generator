"""
app/models/draft.py
Draft (Reorder) related Pydantic models.
Define the structure of reorder draft data.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, Dict, Any, Literal
from datetime import datetime


class AIReasoning(BaseModel):
    """
    AI reasoning structure for draft calculation.
    """
    base_sales: float = Field(description="Base daily sales")
    trend_factor: float = Field(description="Trend adjustment factor")
    trend_explanation: str = Field(description="Why this trend factor")
    seasonal_factor: float = Field(description="Seasonal multiplier")
    seasonal_explanation: str = Field(description="Why this seasonal factor")
    safety_stock: float = Field(description="Safety stock units")
    safety_explanation: str = Field(description="Why this safety stock")
    coverage_days: int = Field(description="Target coverage days")
    current_stock: int = Field(description="Current inventory")
    final_quantity: int = Field(description="Final suggested quantity")
    calculation_breakdown: str = Field(
        description="Human-readable calculation formula"
    )
    
    model_config = ConfigDict( 
        json_schema_extra = {
            "example": {
                "base_sales": 3.2,
                "trend_factor": 1.25,
                "trend_explanation": "Sales trending up 25%",
                "seasonal_factor": 2.0,
                "seasonal_explanation": "Peak winter season (December)",
                "safety_stock": 22.0,
                "safety_explanation": "Moderate sales volatility",
                "coverage_days": 30,
                "current_stock": 23,
                "final_quantity": 180,
                "calculation_breakdown": "(3.2 daily × 1.25 trend × 2.0 seasonal × 30 days) + 22 safety"
            }
        }
    )

class DraftCreate(BaseModel):
    """
    Request body for creating a reorder draft.
    """
    product_id: str = Field(description="Product UUID")
    coverage_days: Optional[int] = Field(
        30,
        ge=7,
        le=90,
        description="Days of stock to maintain (default: 30)"
    )
    
    @field_validator('coverage_days')
    @classmethod
    def validate_coverage_days(cls, v):
        """Ensure coverage days is reasonable"""
        if v is not None and (v < 7 or v > 90):
            raise ValueError('Coverage days must be between 7 and 90')
        return v
    
    model_config = ConfigDict( 
        json_schema_extra = {
            "example": {
                "product_id": "123e4567-e89b-12d3-a456-426614174000",
                "coverage_days": 30
            }
        }
    )

class DraftUpdate(BaseModel):
    """
    Request body for updating a draft.
    All fields are optional (user can update any subset).
    """
    user_edited_qty: Optional[int] = Field(
        None,
        ge=0,
        description="User's quantity override"
    )
    lead_time_days: Optional[int] = Field(
        None,
        ge=1,
        le=365,
        description="Vendor lead time in days"
    )
    moq: Optional[int] = Field(
        None,
        ge=1,
        description="Minimum order quantity"
    )
    user_notes: Optional[str] = Field(
        None,
        max_length=500,
        description="User's notes about this draft"
    )
    
    @field_validator('user_edited_qty')
    @classmethod
    def validate_quantity(cls, v):
        """Ensure quantity is reasonable"""
        if v is not None and v < 0:
            raise ValueError('Quantity cannot be negative')
        if v is not None and v > 100000:
            raise ValueError('Quantity seems too large (max: 100,000)')
        return v
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "user_edited_qty": 200,
                "lead_time_days": 14,
                "moq": 50,
                "user_notes": "Adjusted for upcoming promotion"
            }
        }
    )

class DraftResponse(BaseModel):
    """
    Response for draft endpoints.
    """
    id: str = Field(description="Draft UUID")
    product_id: str = Field(description="Product UUID")
    suggested_qty: int = Field(description="AI-suggested quantity")
    coverage_days: int = Field(description="Target coverage days")
    ai_reasoning: AIReasoning = Field(description="Complete AI reasoning")
    user_edited_qty: Optional[int] = Field(
        None,
        description="User's edited quantity (if different)"
    )
    lead_time_days: Optional[int] = Field(
        None,
        description="Vendor lead time"
    )
    moq: Optional[int] = Field(
        None,
        description="Minimum order quantity"
    )
    user_notes: Optional[str] = Field(
        None,
        description="User's notes"
    )
    status: Literal["draft", "completed", "discarded"] = Field(
        description="Draft status"
    )
    created_at: datetime = Field(description="Creation timestamp")
    updated_at: Optional[datetime] = Field(
        None,
        description="Last update timestamp"
    )
    
    model_config = ConfigDict(
        from_attributes = True,
        json_schema_extra = {
            "example": {
                "id": "456e7890-e89b-12d3-a456-426614174001",
                "product_id": "123e4567-e89b-12d3-a456-426614174000",
                "suggested_qty": 180,
                "coverage_days": 30,
                "ai_reasoning": {
                    "base_sales": 3.2,
                    "trend_factor": 1.25,
                    "trend_explanation": "Sales trending up 25%",
                    "seasonal_factor": 2.0,
                    "seasonal_explanation": "Peak winter season",
                    "safety_stock": 22.0,
                    "safety_explanation": "Moderate volatility",
                    "coverage_days": 30,
                    "current_stock": 23,
                    "final_quantity": 180,
                    "calculation_breakdown": "(3.2 × 1.25 × 2.0 × 30) + 22"
                },
                "user_edited_qty": None,
                "lead_time_days": 14,
                "moq": 50,
                "user_notes": None,
                "status": "draft",
                "created_at": "2025-12-21T10:30:00Z",
                "updated_at": None
            }
        }
    )