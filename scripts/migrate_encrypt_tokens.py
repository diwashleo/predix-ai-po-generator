"""
One-time migration script to encrypt existing access tokens.
Run this ONCE after deploying encryption changes.
"""

import sys
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.db.models.store import Store
from app.services.encryption import encryption_service


def migrate_tokens():
    """Encrypt all existing plain-text tokens."""
    
    print("=" * 60)
    print("🔐 MIGRATING ACCESS TOKENS TO ENCRYPTED FORMAT")
    print("=" * 60)
    print()
    
    db: Session = SessionLocal()
    
    try:
        # Get all stores
        stores = db.query(Store).all()
        
        if not stores:
            print("No stores found. Nothing to migrate.")
            return
        
        print(f"Found {len(stores)} store(s) to migrate...\n")
        
        migrated_count = 0
        skipped_count = 0
        error_count = 0
        
        for store in stores:
            try:
                # Check if token is already encrypted
                # Encrypted tokens are longer and contain certain characters
                if len(store.shopify_access_token) > 200:
                    print(f"⏭️  Skipping {store.shopify_store_url} (already encrypted)")
                    skipped_count += 1
                    continue
                
                # Encrypt the token
                encrypted_token = encryption_service.encrypt(store.shopify_access_token)
                
                # Update in database
                store.shopify_access_token = encrypted_token
                
                print(f"✅ Encrypted token for {store.shopify_store_url}")
                migrated_count += 1
                
            except Exception as e:
                print(f"❌ Failed to encrypt token for {store.shopify_store_url}: {e}")
                error_count += 1
        
        # Commit all changes
        if migrated_count > 0:
            print("\n💾 Committing changes to database...")
            db.commit()
            print("✅ Changes committed successfully!")
        
        print()
        print("=" * 60)
        print("MIGRATION COMPLETE")
        print("=" * 60)
        print(f"✅ Migrated: {migrated_count}")
        print(f"⏭️  Skipped: {skipped_count}")
        print(f"❌ Errors: {error_count}")
        print("=" * 60)
        
        if error_count > 0:
            print("\n⚠️  Some tokens failed to encrypt. Please investigate.")
            sys.exit(1)
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        db.rollback()
        sys.exit(1)
    
    finally:
        db.close()


if __name__ == "__main__":
    print("\n⚠️  WARNING: This will modify all access tokens in your database!")
    print("⚠️  Make sure you have a backup before proceeding.\n")
    
    response = input("Continue? (yes/no): ")
    
    if response.lower() != "yes":
        print("Migration cancelled.")
        sys.exit(0)
    
    migrate_tokens()