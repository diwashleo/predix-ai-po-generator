"""
OAuth authentication endpoints.
Handles Shopify store connection flow.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models.store import Store
from app.services.shopify.auth import ShopifyAuth
from app.config import settings
import secrets

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/shopify/install")
async def shopify_install(
    shop: str = Query(..., description="Shopify store domain (e.g., mystore.myshopify.com)")
):
    """
    Step 1: Generate Shopify OAuth URL and redirect user.
    
    Flow:
    1. User enters their shop domain (e.g., "mystore.myshopify.com")
    2. We generate authorization URL
    3. Redirect user to Shopify to approve permissions
    
    Query Params:
        shop: Shopify store domain
        
    Example:
        GET /api/v1/auth/shopify/install?shop=mystore.myshopify.com
        
    Returns:
        Redirect to Shopify authorization page
    """
    print(f"\n🏪 New store installation request: {shop}")
    
    # Initialize OAuth handler
    auth = ShopifyAuth(
        api_key=settings.SHOPIFY_API_KEY,
        api_secret=settings.SHOPIFY_API_SECRET,
        redirect_uri=settings.SHOPIFY_REDIRECT_URI,
        scopes=settings.SHOPIFY_SCOPES
    )
    
    try:
        # Validate and normalize shop domain
        shop_domain = auth.validate_shop_domain(shop)
        
        # Generate random state for CSRF protection
        state = secrets.token_urlsafe(32)
        
        # TODO: In production, store state in Redis/database with expiration
        # For now, we'll skip state verification (NOT RECOMMENDED FOR PRODUCTION)
        
        # Generate authorization URL
        auth_url = auth.generate_install_url(
            shop_domain=shop_domain,
            state=state
        )
        
        print(f"✅ Generated auth URL, redirecting to Shopify...")
        
        # Redirect user to Shopify
        return RedirectResponse(url=auth_url)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Installation error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate install URL: {str(e)}"
        )


@router.get("/shopify/callback")
async def shopify_callback(
    request: Request,
    shop: str = Query(..., description="Shop domain"),
    code: str = Query(..., description="Authorization code from Shopify"),
    hmac: str = Query(..., description="HMAC signature for verification"),
    db: Session = Depends(get_db)
):
    """
    Step 2: Handle Shopify OAuth callback.
    
    After user approves, Shopify redirects here with:
    - shop: Store domain
    - code: Temporary authorization code
    - hmac: Signature to verify request is from Shopify
    - timestamp, state, etc.
    
    We will:
    1. Verify HMAC (security check)
    2. Exchange code for access token
    3. Save store to database
    4. Redirect to dashboard (or trigger sync)
    
    Query Params:
        shop: Shopify store domain
        code: Temporary authorization code
        hmac: HMAC signature
        
    Returns:
        Success message with store_id
    """
    print(f"\n🔄 OAuth callback received from {shop}")
    
    # Initialize OAuth handler
    auth = ShopifyAuth(
        api_key=settings.SHOPIFY_API_KEY,
        api_secret=settings.SHOPIFY_API_SECRET,
        redirect_uri=settings.SHOPIFY_REDIRECT_URI,
        scopes=settings.SHOPIFY_SCOPES
    )
    
    try:
        # Step 1: Verify HMAC signature (CRITICAL for security!)
        query_params = dict(request.query_params)
        
        if not auth.verify_hmac(query_params):
            print(f"❌ HMAC verification failed for {shop}")
            raise HTTPException(
                status_code=403,
                detail="Invalid HMAC signature - request may be forged"
            )
        
        print("✅ HMAC verified - request is legitimate")
        
        # Step 2: Validate shop domain
        shop_domain = auth.validate_shop_domain(shop)
        
        # Step 3: Exchange code for access token
        print(f"🔄 Exchanging code for access token...")
        access_token = await auth.exchange_code_for_token(
            shop_domain=shop_domain,
            code=code
        )
        
        # Step 4: Check if store already exists
        existing_store = db.query(Store).filter(
            Store.shopify_store_url == shop_domain
        ).first()
        
        if existing_store:
            print(f"♻️  Store already exists, updating token...")
            # Update existing store
            existing_store.shopify_access_token = access_token  # TODO: Encrypt this!
            existing_store.subscription_status = "trial"
            db.commit()
            store_id = str(existing_store.id)
        else:
            print(f"✨ Creating new store record...")
            # Create new store
            new_store = Store(
                shopify_store_url=shop_domain,
                shopify_access_token=access_token,  # TODO: Encrypt this!
                subscription_status="trial"
            )
            db.add(new_store)
            db.commit()
            db.refresh(new_store)
            store_id = str(new_store.id)
        
        print(f"✅ Store saved successfully!")
        print(f"   Store ID: {store_id}")
        print(f"   Domain: {shop_domain}")
        
        # Step 5: TODO - Trigger first sync in background
        # For now, we'll return success and sync manually
        
        return {
            "success": True,
            "message": "Store connected successfully!",
            "store_id": store_id,
            "shop_domain": shop_domain,
            "next_steps": "Run initial sync to import products"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Callback error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to complete OAuth flow: {str(e)}"
        )


@router.get("/shopify/test-connection/{store_id}")
async def test_shopify_connection(
    store_id: str,
    db: Session = Depends(get_db)
):
    """
    Test endpoint to verify Shopify connection works.
    
    Makes a simple API call to Shopify to confirm token is valid.
    
    Path Params:
        store_id: Store UUID
        
    Returns:
        Shop info if connection successful
    """
    print(f"\n🧪 Testing connection for store {store_id}")
    
    # Get store from database
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(
            status_code=404,
            detail=f"Store {store_id} not found"
        )
    
    # Try making a simple API call
    import httpx
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://{store.shopify_store_url}/admin/api/2024-01/shop.json",
                headers={
                    "X-Shopify-Access-Token": store.shopify_access_token,
                    "Content-Type": "application/json"
                },
                timeout=10.0
            )
            
            if response.status_code == 200:
                shop_data = response.json()["shop"]
                print(f"✅ Connection successful!")
                print(f"   Shop Name: {shop_data.get('name')}")
                print(f"   Email: {shop_data.get('email')}")
                
                return {
                    "success": True,
                    "message": "Connection working!",
                    "shop_info": {
                        "name": shop_data.get("name"),
                        "email": shop_data.get("email"),
                        "domain": shop_data.get("domain"),
                        "currency": shop_data.get("currency")
                    }
                }
            else:
                print(f"❌ API call failed: {response.status_code}")
                print(f"   Response: {response.text}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Shopify API error: {response.text}"
                )
                
    except httpx.RequestError as e:
        print(f"❌ Network error: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Failed to connect to Shopify: {str(e)}"
        )