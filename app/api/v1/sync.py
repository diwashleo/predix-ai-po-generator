"""
app/api/v1/sync.py
Sync API endpoints.
Trigger manual syncs and check sync status.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models.store import Store
from app.db.models.product import Product
from app.services.shopify.sync import ShopifySync
from app.models.common import SuccessResponse
from typing import Dict
from app.services.rate_limiter import limiter
from app.config import settings 
from app.db.models.user import User
from app.api.dependencies.auth import get_current_user

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/stores/{store_id}", status_code=202)
@limiter.limit(settings.RATE_LIMIT_SYNC)
async def trigger_sync(
    request: Request,  # required by limiter
    store_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Trigger manual sync for a store.

    Rate limit: 2 requests per hour (sync is expensive!)
    
    This will:
    1. Fetch all products from Shopify
    2. Classify them with AI
    3. Fetch real sales data from orders
    4. Calculate risk levels
    5. Auto-generate vendor drafts
    6. Save everything to database
    
    Path Params:
        store_id: Store UUID
      
    Returns:
        Sync status message
        
    Note:
        Sync runs synchronously and may take 1-2 minutes for large catalogs.
    """
    print(f"\n🔄 Manual sync triggered for store {store_id}")
    
    # SECURITY CHECK: Verify user owns this store
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id  # ← CRITICAL
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Store not found or you don't have permission."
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
        # Run sync (uses real Shopify orders)
        result = await sync_service.sync_all()
        
        return {
            "success": True,
            "message": "Sync completed successfully",
            "store_id": store_id,
            "details": result
        }
        
    except Exception as e:
        print(f"❌ Sync failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Sync failed: {str(e)}"
        )


@router.get("/stores/{store_id}/status")
async def get_sync_status(
    store_id: str,
    current_user: User = Depends(get_current_user),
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
    # SECURITY CHECK: Verify user owns this store
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id  # ← CRITICAL
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Store not found or you don't have permission."
        )
    
    # Get product counts
    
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
    current_user: User = Depends(get_current_user),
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
    # SECURITY CHECK: Verify user owns this store
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id  # ← CRITICAL
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Store not found or you don't have permission."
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
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to sync location: {str(e)}"
        )


@router.post("/trigger-now")
async def trigger_sync_now():
    """
    DEV/TEST ONLY: Trigger scheduler manually (don't wait for hourly).
    
    Manually triggers the hourly sync job immediately.
    Useful for testing without waiting.
    
    Returns:
        Success message with sync summary
    """
    from app.services.scheduler.sync_scheduler import scheduler
    
    print("🔄 Manual scheduler trigger...")
    
    try:
        await scheduler.sync_all_stores()
        
        return {
            "success": True,
            "message": "Manual sync triggered and completed"
        }
    except Exception as e:
        print(f"❌ Manual sync failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Manual sync failed: {str(e)}"
        )


@router.get("/scheduler/status")
async def get_scheduler_status():
    """
    Get scheduler status and next scheduled run times.
    
    Shows when the next automatic sync will occur.
    
    Returns:
        Scheduler status and job list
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
        "jobs": jobs,
        "total_jobs": len(jobs)
    }

@router.post("/stores/{store_id}/background", status_code=202)
@limiter.limit(settings.RATE_LIMIT_SYNC)
async def trigger_sync_background(
    request: Request,
    store_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Trigger sync in background (non-blocking).
    
    Returns immediately, sync runs in background.
    Use GET /sync/stores/{store_id}/status to check progress.
    """
    # Get store
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    
    # Define background function
    async def run_sync():
        from app.db.session import SessionLocal
        db_bg = SessionLocal()
        
        try:
            sync_service = ShopifySync(
                db=db_bg,
                store_id=str(store.id),
                shop_domain=store.shopify_store_url,
                access_token=store.shopify_access_token
            )
            await sync_service.sync_all()
        finally:
            db_bg.close()
    
    # Add to background tasks
    background_tasks.add_task(run_sync)
    
    return {
        "success": True,
        "message": "Sync started in background",
        "store_id": store_id,
        "status_url": f"/api/v1/sync/stores/{store_id}/status"
    }