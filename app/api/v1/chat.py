"""
Chat API endpoints.
Handles user questions about products and drafts using AI.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.chat import ChatRequest, ChatResponse
from app.db.session import get_db
from app.db.models.product import Product
from app.db.models.draft import Draft
from app.services.ai.client import AIClient

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat_query(
    request: ChatRequest,
    db: Session = Depends(get_db)
):
    """
    Answer user questions about inventory, risk, or reorder quantities.
    
    Uses YOUR AI Client to generate natural language explanations.
    
    Context is loaded based on provided IDs:
    - product_id: Adds product info (stock, risk level)
    - draft_id: Adds draft reasoning (calculation breakdown)
    
    Examples:
    - "Why is this product high risk?"
    - "How did you calculate this quantity?"
    - "What happens if I wait 5 more days?"
    """
    
    print(f"\n💬 Chat query: {request.message}")
    
    # Load context if provided
    product_data = {}
    draft_reasoning = {}
    
    # Load product context
    if request.product_id:
        product = db.query(Product).filter(Product.id == request.product_id).first()
        
        if product:
            product_data = {
                "title": product.title,
                "current_stock": product.current_stock,
                "days_left": float(product.days_left) if product.days_left else 0,
                "risk_level": product.risk_level or "Safe"
            }
            print(f"   ✓ Loaded product context: {product.title}")
        else:
            print(f"   ⚠️  Product {request.product_id} not found")
    
    # Load draft context
    if request.draft_id:
        draft = db.query(Draft).filter(Draft.id == request.draft_id).first()
        
        if draft:
            draft_reasoning = draft.ai_reasoning or {}
            print(f"   ✓ Loaded draft reasoning")
        else:
            print(f"   ⚠️  Draft {request.draft_id} not found")
    
    # Generate AI explanation using YOUR AI Client
    print(f"   🤖 Generating AI explanation...")
    
    ai_client = AIClient()
    response_text = await ai_client.explain_draft_reasoning(
        user_question=request.message,
        draft_reasoning=draft_reasoning,
        product_data=product_data
    )
    
    print(f"   ✅ Response generated ({len(response_text)} chars)\n")
    
    return ChatResponse(response=response_text)