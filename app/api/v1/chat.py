"""
app/api/v1/chat.py
Chat API endpoints.
Handles user questions about products and vendor drafts using AI.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
from app.db.session import get_db
from app.db.models.product import Product
from app.db.models.store import Store
from app.db.models.user import User
from app.db.models.vendor_drafts import VendorDraft
from app.db.models.vendor_draft_items import VendorDraftItem
from app.services.ai.client import AIClient
from app.models.chat import ChatRequest, ChatResponse
from app.services.vendor_draft_service import VendorDraftService
from app.services.rate_limiter import limiter
from app.config import settings
from app.api.dependencies.auth import get_current_user 

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("", response_model=ChatResponse)
@limiter.limit(settings.RATE_LIMIT_CHAT)
async def chat_query(
    request: Request, # required by limiter
    chat_request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Answer user questions about inventory, risk, or reorder quantities.
    
    Uses AI Client to generate natural language explanations.
    
    Context is loaded based on provided IDs:
    - product_id: Adds product info (stock, risk level, sales trends)
    - vendor_draft_id: Adds draft summary (vendor, total products)
    - vendor_draft_item_id: Adds specific product reasoning in draft
    
    Examples:
    - "Why is this product high risk?"
    - "How did you calculate this quantity?"
    - "What happens if I wait 5 more days?"
    - "Why is Winter Jacket quantity so high?"
    """

    print(f"\n💬 Chat query: {chat_request.message}")
    
    # We need to determine the store_id from the context (product or draft)
    store_id = None
    
    # Try to get store_id from product
    if chat_request.product_id:
        product = db.query(Product).filter(Product.id == chat_request.product_id).first()
        if product:
            store_id = product.store_id
    
    # Try to get store_id from vendor draft
    elif chat_request.vendor_draft_id:
        vendor_draft = db.query(VendorDraft).filter(
            VendorDraft.id == chat_request.vendor_draft_id
        ).first()
        if vendor_draft:
            store_id = vendor_draft.store_id
    
    # Try to get store_id from draft item
    elif chat_request.vendor_draft_item_id:
        draft_item = db.query(VendorDraftItem).filter(
            VendorDraftItem.id == chat_request.vendor_draft_item_id
        ).first()
        if draft_item and draft_item.draft:
            store_id = draft_item.draft.store_id
    
    # If no context provided or not found, reject
    if not store_id:
        raise HTTPException(
            status_code=400,
            detail="Please provide product_id, vendor_draft_id, or vendor_draft_item_id for context."
        )
    
    # SECURITY CHECK: Verify user owns this store
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. You don't have permission to access this resource."
        )

    context = {}
    product_data = {}
    draft_reasoning = {}
    vendor_draft_data = {}
    
    # Load product context
    if chat_request.product_id:
        product = db.query(Product).filter(Product.id == chat_request.product_id).first()
        
        if product:
            product_data = {
                "title": product.title,
                "sku": product.sku,
                "current_stock": product.current_stock,
                "days_left": float(product.days_left) if product.days_left else 0,
                "risk_level": product.risk_level or "Safe",
                "daily_avg": float(product.daily_avg or 0),
                "trend_factor": float(product.trend_factor or 1.0),
                "volatility": float(product.volatility or 0),
                "vendor": {
                    "id": str(product.vendor.id) if getattr(product, 'vendor', None) and getattr(product.vendor, 'id', None) else None,
                    "name": product.vendor.name if getattr(product, 'vendor', None) else None,
                },
                "seasonal_factor": float(product.seasonal_factor or 1.0) if hasattr(product, 'seasonal_factor') else 1.0
            }
            context["product"] = product_data
            print(f"   ✓ Loaded product context: {product.title}")
        else:
            print(f"   ⚠️  Product {chat_request.product_id} not found")
    
    # Load vendor draft context (summary)
    if chat_request.vendor_draft_id:
        vendor_draft = db.query(VendorDraft).filter(
            VendorDraft.id == chat_request.vendor_draft_id
        ).first()
        
        if vendor_draft:
            vendor_draft_data = {
                "vendor_name": vendor_draft.vendor.name,
                "total_products": vendor_draft.total_products,
                "total_quantity": vendor_draft.total_quantity,
                "estimated_cost": float(vendor_draft.estimated_cost or 0),
                "lead_time_days": vendor_draft.vendor.lead_time_days
            }
            context["vendor_draft"] = vendor_draft_data
            print(f"   ✓ Loaded vendor draft context: {vendor_draft.vendor.name}")
        else:
            print(f"   ⚠️  Vendor draft {chat_request.vendor_draft_id} not found")

    # Load specific draft item reasoning (for product-specific questions)
    if chat_request.vendor_draft_item_id:
        draft_item = db.query(VendorDraftItem).filter(
            VendorDraftItem.id == chat_request.vendor_draft_item_id
        ).first()
        
        if draft_item:
            draft_reasoning = draft_item.ai_reasoning or {}
            
            # Also load the product for this item
            product = draft_item.product
            if product:
                product_data = {
                    "title": product.title,
                    "sku": product.sku,
                    "current_stock": draft_item.current_stock,
                    "suggested_qty": draft_item.suggested_qty,
                    "risk_level": draft_item.risk_level,
                    "daily_sales": float(draft_item.daily_sales or 0)
                }
                context["product"] = product_data
            
            context["draft_reasoning"] = draft_reasoning
            print(f"   ✓ Loaded draft item reasoning")
        else:
            print(f"   ⚠️  Draft item {chat_request.vendor_draft_item_id} not found")
    
    # Generate AI explanation
    print(f"   🤖 Generating AI explanation...")
    
    ai_client = AIClient()
    
    # Call the AI explanation method with all context
    response_text = await ai_client.explain_inventory_reasoning(
        user_question=chat_request.message,
        product_data=product_data,
        draft_reasoning=draft_reasoning,
        vendor_draft_data=vendor_draft_data
    )
    
    print(f"   ✅ Response generated ({len(response_text)} chars)\n")
    
    return ChatResponse(
        response=response_text,
        context_loaded=context
    )