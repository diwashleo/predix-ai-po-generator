"""
Replace existing token with new Admin API token.
"""

from app.db.session import SessionLocal
from app.db.models.store import Store
from app.services.encryption import encryption_service

STORE_ID = "84e6cc74-c3e6-41c5-ad0d-bf19af6422a2"

# PASTE YOUR shpat_ TOKEN HERE
NEW_TOKEN = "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"

def replace_token():
    if NEW_TOKEN == "shpat_YOUR_TOKEN_HERE":
        print("❌ ERROR: You need to paste your actual token in the script!")
        return
    
    db = SessionLocal()
    
    try:
        store = db.query(Store).filter(Store.id == STORE_ID).first()
        
        if not store:
            print(f"❌ Store {STORE_ID} not found")
            return
        
        print("="*60)
        print(f"🔧 UPDATING TOKEN FOR: {store.shopify_store_url}")
        print("="*60)
        
        # Validate
        if not NEW_TOKEN.startswith("shpat_"):
            print(f"❌ Invalid token! Must start with 'shpat_'")
            return
        
        print(f"✅ Token format valid: {NEW_TOKEN[:20]}...")
        
        # Encrypt
        print(f"🔐 Encrypting token...")
        encrypted = encryption_service.encrypt(NEW_TOKEN)
        print(f"✅ Encrypted (length: {len(encrypted)})")
        
        # Save
        print(f"💾 Saving to database...")
        store.shopify_access_token = encrypted
        db.commit()
        print(f"✅ Token saved!")
        
        # Verify
        print(f"🧪 Verifying...")
        decrypted = encryption_service.decrypt(encrypted)
        
        if decrypted == NEW_TOKEN:
            print(f"✅ Verification successful!")
        else:
            print(f"❌ Verification failed!")
            db.rollback()
            return
        
        print()
        print("="*60)
        print("🎉 SUCCESS! Token updated!")
        print("="*60)
        print()
        print("Next: Test your connection")
        print(f"Visit: http://localhost:8000/api/v1/auth/shopify/test-connection/{STORE_ID}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    replace_token()