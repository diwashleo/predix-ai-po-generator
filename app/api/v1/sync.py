"""
Sync API endpoints.
Trigger manual syncs and check sync status.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models.store import Store
from app.services.shopify.sync import ShopifySync
from app.models.common import SuccessResponse
from typing import Dict

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/stores/{store_id}", status_code=202)
async def trigger_sync(
    store_id: str,
    background_tasks: BackgroundTasks,
    use_mock_sales: bool = True,
    db: Session = Depends(get_db)
):
    """
    Trigger manual sync for a store.
    
    This will:
    1. Fetch all products from Shopify
    2. Classify them with AI
    3. Generate/fetch sales history
    4. Calculate risk levels
    5. Save everything to database
    
    Path Params:
        store_id: Store UUID
        
    Query Params:
        use_mock_sales: If True, generate mock sales data (default: True)
        
    Returns:
        Sync status message
        
    Note:
        This runs synchronously for now (blocks until complete).
        In production, use background tasks or queue system.
    """
    print(f"\n🔄 Manual sync triggered for store {store_id}")
    
    # Get store
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(
            status_code=404,
            detail=f"Store {store_id} not found"
        )
    
    print(f"   Store: {store.shopify_store_url}")
    
    # Initialize sync service
    sync_service = ShopifySync(
        db=db,
        store_id=str(store.id),
        shop_domain=store.shopify_store_url,
        access_token=store.shopify_access_token
    )
    
    try:
        # Run sync (this will take a while!)
        result = await sync_service.sync_all(use_mock_sales=use_mock_sales)
        
        return {
            "success": True,
            "message": "Sync completed successfully",
            "store_id": store_id,
            "details": result
        }
        
    except Exception as e:
        print(f"❌ Sync failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Sync failed: {str(e)}"
        )


@router.get("/stores/{store_id}/status")
async def get_sync_status(
    store_id: str,
    db: Session = Depends(get_db)
):
    """
    Get last sync status for a store.
    
    Returns when last sync occurred and basic stats.
    
    Path Params:
        store_id: Store UUID
        
    Returns:
        Last sync info and product counts
    """
    # Get store
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(
            status_code=404,
            detail=f"Store {store_id} not found"
        )
    
    # Get product counts
    from app.db.models.product import Product
    
    total_products = db.query(Product).filter(
        Product.store_id == store_id
    ).count()
    
    high_risk = db.query(Product).filter(
        Product.store_id == store_id,
        Product.risk_level == "High"
    ).count()
    
    medium_risk = db.query(Product).filter(
        Product.store_id == store_id,
        Product.risk_level == "Medium"
    ).count()
    
    safe = db.query(Product).filter(
        Product.store_id == store_id,
        Product.risk_level == "Safe"
    ).count()
    
    return {
        "store_id": store_id,
        "shop_domain": store.shopify_store_url,
        "last_sync_at": store.last_sync_at.isoformat() if store.last_sync_at else None,
        "products": {
            "total": total_products,
            "high_risk": high_risk,
            "medium_risk": medium_risk,
            "safe": safe
        },
        "needs_sync": store.last_sync_at is None
    }


@router.post("/stores/{store_id}/location", response_model=SuccessResponse)
async def sync_store_location(
    store_id: str,
    db: Session = Depends(get_db)
):
    """
    Sync store location info (for hemisphere detection).
    
    This is automatically called during full sync, but can be triggered separately.
    
    Path Params:
        store_id: Store UUID
        
    Returns:
        Success message with location info
    """
    # Get store
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(
            status_code=404,
            detail=f"Store {store_id} not found"
        )
    
    # Initialize sync service
    sync_service = ShopifySync(
        db=db,
        store_id=str(store.id),
        shop_domain=store.shopify_store_url,
        access_token=store.shopify_access_token
    )
    
    try:
        location = await sync_service.sync_store_location()
        
        return SuccessResponse(
            message=f"Store location updated: {location['country']} ({location['hemisphere']} hemisphere)"
        )
        
    except Exception as e:
        print(f"❌ Location sync failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to sync location: {str(e)}"
        )

#Testing manual Trigger
@router.post("/trigger-now")
async def trigger_sync_now():
    """
    DEV ONLY: Trigger scheduler manually (don't wait for hourly).
    
    Use this for testing the scheduler without waiting.
    """
    from app.services.scheduler.sync_scheduler import scheduler
    
    print("🔄 Manual scheduler trigger...")
    await scheduler.sync_all_stores()
    
    return {
        "success": True,
        "message": "Sync triggered manually"
    }

@router.get("/scheduler/status")
async def get_scheduler_status():
    """
    Get scheduler status and next run times.
    """
    from app.services.scheduler.sync_scheduler import scheduler
    
    jobs = []
    for job in scheduler.scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger": str(job.trigger)
        })
    
    return {
        "running": scheduler.scheduler.running,
        "jobs": jobs
    }