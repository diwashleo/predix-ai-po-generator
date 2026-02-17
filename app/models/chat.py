"""
app/models/chat.py
Chat-related Pydantic models.
Define the structure of chat requests/responses.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional


class ChatRequest(BaseModel):
    """
    Request body for chat endpoint.
    """
    message: str = Field(
        description="User's question",
        min_length=3,
        max_length=500
    )
    product_id: Optional[str] = Field(
        None,
        description="Product UUID for context (optional)"
    )
    vendor_draft_id: Optional[str] = Field(  # Changed from draft_id
        None,
        description="Vendor draft UUID for context (optional)"
    )
    vendor_draft_item_id: Optional[str] = Field(  # NEW
        None,
        description="Specific draft item UUID for detailed reasoning (optional)"
    )
    
    @field_validator('message')
    @classmethod
    def validate_message(cls, v):
        """Validate message content"""
        v = v.strip()
        if len(v) < 3:
            raise ValueError('Message too short (minimum 3 characters)')
        if len(v) > 500:
            raise ValueError('Message too long (maximum 500 characters)')
        return v
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "message": "Why is the Winter Jacket quantity so high?",
                "product_id": "123e4567-e89b-12d3-a456-426614174000",
                "vendor_draft_id": "456e7890-e89b-12d3-a456-426614174001",
                "vendor_draft_item_id": None
            }
        }
    )


class ChatResponse(BaseModel):
    """
    Response from chat endpoint.
    """
    response: str = Field(
        description="AI-generated explanation"
    )
    context_loaded: dict = Field(
        default_factory=dict,
        description="What context was used for the response"
    )
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "response": "The 180-unit suggestion factors in: (1) Your base sales of 4.2 units/day, (2) A 15% upward trend, (3) A 2.0x seasonal multiplier for winter, (4) 30 days coverage, plus (5) 7 days safety stock. Calculation: (4.2 × 1.15 × 2.0 × 30) + (4.2 × 7) - 10 current = 180 units.",
                "context_loaded": {
                    "product": {
                        "title": "Winter Jacket",
                        "current_stock": 10,
                        "risk_level": "High"
                    }
                }
            }
        }
    )