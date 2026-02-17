"""
app/services/scheduler/sync_scheduler.py
Background Sync Scheduler.
Runs hourly syncs for all connected stores.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session
from datetime import datetime
from app.db.session import SessionLocal
from app.db.models.store import Store
from app.services.shopify.sync import ShopifySync
import asyncio


class SyncScheduler:
    """
    Background scheduler for automatic syncs.
    
    Runs hourly syncs for all active stores.
    """
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        print("📅 SyncScheduler initialized")
    
    def start(self):
        """
        Start the scheduler.
        
        Schedules:
        - Hourly sync: Every hour at :00
        """
        # Schedule hourly sync (every hour at :00 minutes)
        self.scheduler.add_job(
            func=self.sync_all_stores,
            trigger=CronTrigger(minute=0),  # Run at :00 of every hour
            id='hourly_sync',
            name='Hourly Sync - All Stores',
            replace_existing=True
        )
        
        self.scheduler.start()
        print("✅ Scheduler started - Hourly sync enabled")
        print("   Next sync: Top of next hour")
    
    def stop(self):
        """Stop the scheduler."""
        self.scheduler.shutdown()
        print("🛑 Scheduler stopped")
    
    async def sync_all_stores(self):
        """
        Sync all active stores.
        
        This is called every hour by the scheduler.
        """
        print(f"\n{'='*70}")
        print(f"🕐 SCHEDULED SYNC STARTED - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*70}\n")
        
        # Create database session
        db = SessionLocal()
        
        # ADD THESE TRACKING VARIABLES
        success_count = 0
        failed_stores = []
        total_products = 0
        total_duration = 0.0

        try:
            # Get all active stores
            stores = db.query(Store).filter(
                Store.subscription_status.in_(['trial', 'active'])
            ).all()
            
            if not stores:
                print("⚠️  No active stores to sync")
                return
            
            print(f"📋 Found {len(stores)} active store(s) to sync\n")
            
            # Sync each store
            for idx, store in enumerate(stores, 1):
                print(f"[{idx}/{len(stores)}] Syncing: {store.shopify_store_url}")
                
                try:
                    sync_service = ShopifySync(
                        db=db,
                        store_id=str(store.id),
                        shop_domain=store.shopify_store_url,
                        access_token=store.shopify_access_token
                    )
                    
                    result = await sync_service.sync_all()

                    # TRACK SUCCESS
                    success_count += 1
                    total_products += result.get('products_synced', 0)
                    total_duration += result.get('duration_seconds', 0)

                    print(f"✅ {store.shopify_store_url} synced successfully")
                    print(f"   Products: {result['products_synced']}")
                    print(f"   Duration: {result['duration_seconds']:.1f}s\n")
                    
                except Exception as e:
                    # TRACK FAILURE
                    failed_stores.append({
                        'url': store.shopify_store_url,
                        'error': str(e)
                    })
                    print(f"❌ Failed to sync {store.shopify_store_url}: {e}\n")
                    continue
            
            # PRINT SUMMARY
            print(f"{'='*70}")
            print(f"✅ SCHEDULED SYNC COMPLETED")
            print(f"{'='*70}")
            print(f"📊 Summary:")
            print(f"   Success: {success_count}/{len(stores)} stores")
            print(f"   Total products: {total_products}")
            print(f"   Total duration: {total_duration:.1f}s")
            
            if failed_stores:
                print(f"\n❌ Failed Stores ({len(failed_stores)}):")
                for failure in failed_stores:
                    print(f"   - {failure['url']}")
                    print(f"     Error: {failure['error']}")
            
            print(f"{'='*70}\n")
            
        except Exception as e:
            print(f"❌ Scheduled sync error: {e}")
        
        finally:
            db.close()
    
    def trigger_manual_sync(self):
        """
        Trigger immediate sync (for testing).
        
        This bypasses the schedule and runs sync right now.
        """
        print("🔄 Manual sync triggered...")
        asyncio.create_task(self.sync_all_stores())


# Global scheduler instance
scheduler = SyncScheduler()