"""
Tests for Pydantic models.
Run with: pytest tests/test_models.py -v
"""

import pytest
from pydantic import ValidationError
from app.models.product import ProductResponse, ProductDetail
from app.models.draft import DraftCreate, DraftUpdate
from app.models.chat import ChatRequest
from app.models.common import ErrorResponse


def test_product_response_valid():
    """Test valid product response"""
    data = {
        "id": "123e4567-e89b-12d3-a456-426614174000",
        "sku": "WJ-001",
        "title": "Winter Jacket",
        "vendor": "SupplyCo",
        "current_stock": 23,
        "daily_avg": 3.2,
        "days_left": 7.2,
        "risk_level": "High",
        "low_confidence": False
    }
    
    product = ProductResponse(**data)
    assert product.sku == "WJ-001"
    assert product.risk_level == "High"
    print("✓ ProductResponse validation passed")


def test_draft_create_valid():
    """Test valid draft creation"""
    data = {
        "product_id": "123e4567-e89b-12d3-a456-426614174000",
        "coverage_days": 30
    }
    
    draft = DraftCreate(**data)
    assert draft.coverage_days == 30
    print("✓ DraftCreate validation passed")


def test_draft_create_invalid_coverage():
    """Test invalid coverage days"""
    data = {
        "product_id": "123e4567-e89b-12d3-a456-426614174000",
        "coverage_days": 150  # Too high
    }
    
    with pytest.raises(ValidationError) as exc_info:
        DraftCreate(**data)
    
    assert "coverage_days" in str(exc_info.value)
    print("✓ DraftCreate validation error caught correctly")


def test_chat_request_valid():
    """Test valid chat request"""
    data = {
        "message": "Why is this quantity so high?",
        "product_id": "123e4567-e89b-12d3-a456-426614174000"
    }
    
    chat = ChatRequest(**data)
    assert len(chat.message) >= 3
    print("✓ ChatRequest validation passed")


def test_chat_request_message_too_short():
    """Test chat message too short"""
    data = {
        "message": "hi"
    }
    
    with pytest.raises(ValidationError) as exc_info:
        ChatRequest(**data)
    
    assert "message" in str(exc_info.value).lower()
    print("✓ ChatRequest short message error caught")


def test_draft_update_negative_quantity():
    """Test negative quantity validation"""
    data = {
        "user_edited_qty": -10
    }
    
    with pytest.raises(ValidationError) as exc_info:
        DraftUpdate(**data)
    
    assert "user_edited_qty" in str(exc_info.value).lower()
    print("✓ DraftUpdate negative quantity error caught")


def test_error_response():
    """Test error response format"""
    error = ErrorResponse(
        detail="Product not found",
        error_code="NOT_FOUND",
        field="product_id"
    )
    
    assert error.detail == "Product not found"
    assert error.error_code == "NOT_FOUND"
    print("✓ ErrorResponse format correct")


if __name__ == "__main__":
    test_product_response_valid()
    test_draft_create_valid()
    test_draft_create_invalid_coverage()
    test_chat_request_valid()
    test_chat_request_message_too_short()
    test_draft_update_negative_quantity()
    test_error_response()
    
    print("\n" + "="*50)
    print("✅ All Pydantic model tests passed!")
    print("="*50)