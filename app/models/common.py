"""
app/models/common.py
Common Pydantic models used across the API.
"""

from pydantic import BaseModel, ConfigDict
from typing import Optional


class ErrorResponse(BaseModel):
    """
    Standard error response format.
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "detail": "Product not found",
                "error_code": "NOT_FOUND",
                "field": "product_id"
            }
        }
    )
    
    detail: str
    error_code: Optional[str] = None
    field: Optional[str] = None


class SuccessResponse(BaseModel):
    """
    Standard success response format.
    """
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "Operation completed successfully"
            }
        }
    )
    
    message: str