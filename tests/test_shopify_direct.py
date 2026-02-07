"""
Direct test of Shopify API connection.
"""

import httpx
import asyncio
from app.db.session import SessionLocal
from app.db.models.store import Store
from app.services.encryption import encryption_service

STORE_ID = "84e6cc74-c3e6-41c5-ad0d-bf19af6422a2"

async def test_direct():
    db = SessionLocal()
    
    try:
        # Get store
        store = db.query(Store).filter(Store.id == STORE_ID).first()
        
        if not store:
            print(f"❌ Store not found")
            return
        
        print(f"📍 Store: {store.shopify_store_url}")
        
        # Decrypt token
        print(f"🔓 Decrypting token...")
        token = encryption_service.decrypt(store.shopify_access_token)
        print(f"✅ Token decrypted: {token[:20]}...")
        
        # Test Shopify API
        print(f"\n🧪 Testing Shopify API...")
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://{store.shopify_store_url}/admin/api/2024-01/shop.json",
                headers={
                    "X-Shopify-Access-Token": token,
                    "Content-Type": "application/json"
                },
                timeout=10.0
            )
            
            print(f"📊 Response status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                shop = data["shop"]
                
                print(f"\n✅ SUCCESS! Connection works!")
                print(f"="*60)
                print(f"Shop Name: {shop.get('name')}")
                print(f"Email: {shop.get('email')}")
                print(f"Domain: {shop.get('domain')}")
                print(f"Currency: {shop.get('currency')}")
                print(f"="*60)
                
            else:
                print(f"\n❌ FAILED!")
                print(f"Status: {response.status_code}")
                print(f"Response: {response.text}")
                
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(test_direct())