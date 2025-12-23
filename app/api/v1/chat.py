"""
Chat API endpoints.
Handles user questions about products and drafts.

This uses YOUR AI Client to generate explanations!
"""

from fastapi import APIRouter, Depends, HTTPException
from app.models.chat import ChatRequest, ChatResponse
from app.models.common import ErrorResponse
from app.services.ai.client import AIClient

# Create router
router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat_query(
    request: ChatRequest
):
    """
    Answer user questions about inventory, risk, or reorder quantities.
    
    This endpoint uses YOUR AI Client to:
    1. Load context (product data, draft reasoning)
    2. Generate natural language explanation
    3. Include specific numbers and actionable suggestions
    
    Request body:
    - message: User's question (3-500 characters)
    - product_id: Product UUID for context (optional)
    - draft_id: Draft UUID for context (optional)
    
    Returns:
    - AI-generated explanation
    
    Errors:
    - 422: Invalid message (too short/long)
    - 404: Product or draft not found
    
    Examples:
    
    General question:
```json
    POST /api/v1/chat
    {
        "message": "How do you calculate reorder quantities?"
    }
```
    
    Product-specific:
```json
    {
        "message": "Why is this product high risk?",
        "product_id": "123e4567-e89b-12d3-a456-426614174000"
    }
```
    
    Draft-specific:
```json
    {
        "message": "Why is the suggested quantity so high?",
        "draft_id": "456e7890-e89b-12d3-a456-426614174001"
    }
```
    """
    
    # TODO: Implement after Dev 3 provides database functions
    # 
    # Step 1: Load context if provided
    # product_data = {}
    # draft_reasoning = {}
    # 
    # if request.product_id:
    #     product = await db_get_product_by_id(request.product_id)
    #     if product:
    #         product_data = {
    #             "title": product.title,
    #             "current_stock": product.current_stock,
    #             "days_left": float(product.days_left) if product.days_left else 0,
    #             "risk_level": product.risk_level
    #         }
    # 
    # if request.draft_id:
    #     draft = await db_get_draft_by_id(request.draft_id)
    #     if draft:
    #         draft_reasoning = draft.ai_reasoning
    # 
    # Step 2: Generate AI explanation using YOUR AI Client
    # ai_client = AIClient()
    # response_text = await ai_client.explain_draft_reasoning(
    #     user_question=request.message,
    #     draft_reasoning=draft_reasoning,
    #     product_data=product_data
    # )
    # 
    # return ChatResponse(response=response_text)
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database functions"
    )