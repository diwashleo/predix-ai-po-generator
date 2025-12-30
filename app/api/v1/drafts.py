"""
Drafts API endpoints.
Handles reorder draft creation, updates, and retrieval.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from app.models.draft import DraftCreate, DraftUpdate, DraftResponse
from app.models.common import SuccessResponse
from app.db.session import get_db
from app.db.models.product import Product
from app.db.models.draft import Draft
from app.db.models.store import Store
from app.db.models.vendor import Vendor
from app.services.calculation.reorder import ReorderEngine
from app.services.ai.client import AIClient

router = APIRouter(prefix="/drafts", tags=["drafts"])


@router.post("", response_model=DraftResponse, status_code=201)
async def create_draft(
    draft_data: DraftCreate,
    db: Session = Depends(get_db)
):
    """
    Generate AI-powered reorder draft.
    
    This endpoint:
    1. REFRESHES product inventory from Shopify (NEW!)
    2. Fetches product data from database
    3. Runs YOUR ReorderEngine to calculate smart quantity
    4. Saves draft to database with complete reasoning
    5. Returns draft with AI explanation
    """
    
    print(f"\n📦 Creating draft for product: {draft_data.product_id}")

    # Refresh product before creating draft
    from app.services.shopify.product_refresh import ProductRefresh
    
    try:
        print(f"🔄 Refreshing product inventory from Shopify...")
        refresher = ProductRefresh(db, str(draft_data.product_id))
        refresh_result = await refresher.refresh()
        
        print(f"   ✓ Current stock: {refresh_result['new_stock']} units")
        if refresh_result['stock_changed']:
            print(f"   ⚠️  Stock changed since last sync: {refresh_result['old_stock']} → {refresh_result['new_stock']}")
    except Exception as e:
        print(f"   ⚠️  Refresh failed (using cached data): {e}")
        # Continue with cached data if refresh fails
    
    # Step 1: Get product from database
    product = db.query(Product).filter(Product.id == draft_data.product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail=f"Product with id {draft_data.product_id} not found"
        )
    
    print(f"   ✓ Product found: {product.title}")
    
    # Step 2: Get store (for location/hemisphere)
    store = db.query(Store).filter(Store.id == product.store_id).first()
    
    if not store:
        raise HTTPException(
            status_code=404,
            detail="Store not found for this product"
        )
    
    # Extract store location (default to Northern hemisphere if missing)
    store_location = store.store_location or {
        "hemisphere": "Northern",
        "country": "US",
        "timezone": "America/New_York"
    }
    
    print(f"   ✓ Store location: {store_location.get('country', 'Unknown')}")
    
    # Step 3: Prepare product data for ReorderEngine
    sales_data = product.sales_data or {
        "last_30_days": [],
        "daily_avg": 0
    }
    
    product_data = {
        "current_stock": product.current_stock,
        "sales_data": sales_data,
        "ai_classification": product.ai_classification,
        "title": product.title
    }
    
    # Step 4: Run YOUR ReorderEngine
    print(f"   🤖 Running AI Reorder Engine...")
    
    ai_client = AIClient()
    engine = ReorderEngine(
        product_data=product_data,
        store_location=store_location,
        ai_client=ai_client
    )
    
    result = await engine.calculate_reorder_quantity(
        coverage_days=draft_data.coverage_days or 30
    )
    
    print(f"   ✓ Suggested quantity: {result['suggested_qty']} units")
    
    # Step 5: Get vendor and learned defaults
    from app.services.vendor.vendor_service import VendorService

    vendor_service = VendorService(db)
    vendor = None
    learned_defaults = {"lead_time_days": None, "moq": None, "has_learned_data": False}

    if product.vendor:
        # Get or create vendor
        vendor = vendor_service.get_or_create_vendor(
            store_id=str(product.store_id),
            vendor_name=product.vendor
        )
        
        # Get learned defaults (vendor lead time + product MOQ)
        learned_defaults = vendor_service.get_draft_defaults(str(product.id))
        
        if learned_defaults['has_learned_data']:
            print(f"   📚 Pre-filling with learned data:")
            if learned_defaults['lead_time_days']:
                print(f"      Vendor lead time: {learned_defaults['lead_time_days']} days")
            if learned_defaults['moq']:
                print(f"      Product MOQ: {learned_defaults['moq']} units")
    
    # Step 6: Create draft in database
    new_draft = Draft(
        store_id=product.store_id,
        product_id=product.id,
        vendor_id=vendor.id if vendor else None,
        suggested_qty=result['suggested_qty'],
        coverage_days=draft_data.coverage_days or 30,
        ai_reasoning=result['reasoning'],
        status='draft',
        lead_time_days=learned_defaults['lead_time_days'],
        moq=learned_defaults['moq']
    )
    
    db.add(new_draft)
    db.commit()
    db.refresh(new_draft)
    
    print(f"   ✅ Draft created: {new_draft.id}\n")
    
    # Step 7: Return draft response
    return DraftResponse(
        id=str(new_draft.id),
        product_id=str(new_draft.product_id),
        suggested_qty=new_draft.suggested_qty,
        coverage_days=new_draft.coverage_days,
        ai_reasoning=new_draft.ai_reasoning,
        user_edited_qty=new_draft.user_edited_qty,
        lead_time_days=new_draft.lead_time_days,
        moq=new_draft.moq,
        user_notes=new_draft.user_notes,
        status=new_draft.status,
        created_at=new_draft.created_at,
        updated_at=new_draft.updated_at
    )


@router.put("/{draft_id}", response_model=DraftResponse)
async def update_draft(
    draft_id: str,
    updates: DraftUpdate,
    db: Session = Depends(get_db)
):
    """
    Update draft with user edits.
    
    Users can override:
    - Quantity (if they disagree with AI suggestion)
    - Lead time (vendor delivery time)
    - MOQ (minimum order quantity)
    - Notes (comments/reasons for changes)
    
    If lead time or MOQ is provided, we "learn" it for the vendor.
    """
    
    # Get draft
    draft = db.query(Draft).filter(Draft.id == draft_id).first()
    
    if not draft:
        raise HTTPException(
            status_code=404,
            detail=f"Draft with id {draft_id} not found"
        )
    
    # Apply updates
    updated_fields = []
    
    if updates.user_edited_qty is not None:
        draft.user_edited_qty = updates.user_edited_qty
        updated_fields.append(f"quantity → {updates.user_edited_qty}")
    
    if updates.lead_time_days is not None:
        draft.lead_time_days = updates.lead_time_days
        updated_fields.append(f"lead time → {updates.lead_time_days} days")
    
    if updates.moq is not None:
        draft.moq = updates.moq
        updated_fields.append(f"MOQ → {updates.moq}")
    
    if updates.user_notes is not None:
        draft.user_notes = updates.user_notes
        updated_fields.append("notes")
    
    draft.updated_at = datetime.utcnow()
    
    # Learn vendor lead time (VENDOR level)
    if updates.lead_time_days is not None and draft.vendor_id:
        from app.services.vendor.vendor_service import VendorService
        
        vendor_service = VendorService(db)
        learned = vendor_service.learn_lead_time(
            vendor_id=str(draft.vendor_id),
            lead_time_days=updates.lead_time_days
        )
        
        if 'error' not in learned:
            print(f"✅ Vendor: {learned['message']}")

    # Learn product MOQ (PRODUCT level)
    if updates.moq is not None:
        from app.services.vendor.vendor_service import VendorService
        
        vendor_service = VendorService(db)
        learned = vendor_service.learn_product_moq(
            product_id=str(draft.product_id),
            moq=updates.moq
        )
        
        if 'error' not in learned:
            print(f"✅ Product: {learned['message']}")
    
    db.commit()
    db.refresh(draft)
    
    print(f"✓ Draft {draft_id} updated: {', '.join(updated_fields)}")
    
    return DraftResponse(
        id=str(draft.id),
        product_id=str(draft.product_id),
        suggested_qty=draft.suggested_qty,
        coverage_days=draft.coverage_days,
        ai_reasoning=draft.ai_reasoning,
        user_edited_qty=draft.user_edited_qty,
        lead_time_days=draft.lead_time_days,
        moq=draft.moq,
        user_notes=draft.user_notes,
        status=draft.status,
        created_at=draft.created_at,
        updated_at=draft.updated_at
    )


@router.get("/{draft_id}", response_model=DraftResponse)
async def get_draft(
    draft_id: str,
    db: Session = Depends(get_db)
):
    """
    Get a single draft by ID.
    
    Returns draft with full AI reasoning breakdown.
    """
    
    draft = db.query(Draft).filter(Draft.id == draft_id).first()
    
    if not draft:
        raise HTTPException(
            status_code=404,
            detail=f"Draft with id {draft_id} not found"
        )
    
    return DraftResponse(
        id=str(draft.id),
        product_id=str(draft.product_id),
        suggested_qty=draft.suggested_qty,
        coverage_days=draft.coverage_days,
        ai_reasoning=draft.ai_reasoning,
        user_edited_qty=draft.user_edited_qty,
        lead_time_days=draft.lead_time_days,
        moq=draft.moq,
        user_notes=draft.user_notes,
        status=draft.status,
        created_at=draft.created_at,
        updated_at=draft.updated_at
    )


@router.delete("/{draft_id}", response_model=SuccessResponse)
async def delete_draft(
    draft_id: str,
    db: Session = Depends(get_db)
):
    """
    Delete (discard) a draft.
    
    Permanently removes draft from database.
    """
    
    draft = db.query(Draft).filter(Draft.id == draft_id).first()
    
    if not draft:
        raise HTTPException(
            status_code=404,
            detail=f"Draft with id {draft_id} not found"
        )
    
    db.delete(draft)
    db.commit()
    
    print(f"✓ Draft {draft_id} deleted")
    
    return SuccessResponse(message="Draft deleted successfully")