"""
Test the callback logic without actually going through OAuth.
"""

import asyncio
from app.db.session import SessionLocal
from app.db.models.store import Store
from app.db.models.user import User
from app.services.shopify.client import ShopifyClient
from app.services.encryption import encryption_service
from app.services.auth.jwt import create_access_token, create_refresh_token
from app.services.auth.password import hash_password
from datetime import datetime
import secrets

async def test_callback_logic():
    db = SessionLocal()
    
    try:
        # Get existing store
        store = db.query(Store).filter(
            Store.shopify_store_url == "mero-pasal-8333.myshopify.com"
        ).first()
        
        if not store:
            print("❌ Store not found")
            return
        
        print(f"📦 Found store: {store.shopify_store_url}")
        
        # Decrypt token
        access_token = encryption_service.decrypt(store.shopify_access_token)
        
        # Get shop info
        print(f"📋 Fetching shop info...")
        shopify_client = ShopifyClient(store.shopify_store_url, access_token)
        shop_info = await shopify_client.get_shop_info()
        
        shop_owner_email = shop_info.get("email")
        shop_owner_name = shop_info.get("shop_owner") or shop_info.get("name")
        
        print(f"📧 Shop owner email: {shop_owner_email}")
        print(f"👤 Shop owner name: {shop_owner_name}")
        
        # Find or create user
        user = db.query(User).filter(User.email == shop_owner_email).first()
        
        if user:
            print(f"✅ User already exists: {user.email}")
            print(f"   User ID: {user.id}")
        else:
            print(f"✨ Creating new user...")
            random_password = secrets.token_urlsafe(16)
            
            user = User(
                email=shop_owner_email,
                password_hash=hash_password(random_password),
                full_name=shop_owner_name,
                is_active=True,
                created_at=datetime.utcnow(),
                last_login_at=datetime.utcnow()
            )
            db.add(user)
            db.flush()
            
            print(f"✅ User created: {user.email}")
            print(f"   User ID: {user.id}")
            print(f"   Temp password: {random_password}")
        
        # Link store to user
        print(f"\n🔗 Linking store to user...")
        store.user_id = user.id
        db.commit()
        
        print(f"✅ Store linked to user!")
        
        # Generate JWT tokens
        print(f"\n🎟️  Generating JWT tokens...")
        jwt_access_token = create_access_token(data={
            "user_id": str(user.id),
            "email": user.email
        })
        
        jwt_refresh_token = create_refresh_token(data={
            "user_id": str(user.id)
        })
        
        print(f"✅ Tokens generated!")
        print(f"\n{'='*60}")
        print(f"ACCESS TOKEN (use for API calls):")
        print(f"{jwt_access_token}")
        print(f"\n{'='*60}")
        print(f"REFRESH TOKEN:")
        print(f"{jwt_refresh_token}")
        print(f"{'='*60}")
        
        # Test the /me endpoint
        print(f"\n🧪 Testing /me endpoint...")
        print(f"\nRun this command:")
        print(f"curl -H 'Authorization: Bearer {jwt_access_token}' http://localhost:8000/api/v1/auth/user/me")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(test_callback_logic())