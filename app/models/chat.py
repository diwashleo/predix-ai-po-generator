"""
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
    draft_id: Optional[str] = Field(
        None,
        description="Draft UUID for context (optional)"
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
                "message": "Why is the Christmas ornament quantity so high?",
                "product_id": "123e4567-e89b-12d3-a456-426614174000",
                "draft_id": "456e7890-e89b-12d3-a456-426614174001"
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
    
    model_config = ConfigDict(
        json_schema_extra = {
            "example": {
                "response": "Here's why I suggested 450 units:\n\n- Your recent sales: 12/day (up 40% from last month)\n- Product: Christmas decoration → peak season right now\n- Seasonal multiplier: 2.2x (December peak)\n- Safety buffer: +70 units (your sales vary a lot)\n- Coverage: 30 days\n\nIf this seems too high, you can:\n- Reduce coverage to 20 days → 320 units\n- Use lower seasonal multiplier → 350 units\n- Or manually adjust before ordering"
            }
        }
    )