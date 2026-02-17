"""
app/api/v1/auth.py
OAuth authentication endpoints.
Handles Shopify store connection flow.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
import secrets
import httpx
from datetime import datetime
from app.db.session import get_db
from app.db.models.store import Store
from app.db.models.user import User
from app.services.shopify.auth import ShopifyAuth
from app.services.shopify.client import ShopifyClient
from app.services.shopify.webhook_manager import WebhookManager
from app.services.encryption import encryption_service
from app.services.auth.jwt import create_access_token, create_refresh_token
from app.services.auth.password import hash_password
from app.services.rate_limiter import limiter
from app.config import settings
from app.services.email.email_service import send_welcome_email

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/shopify/install")
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def shopify_install(
    request: Request,  # required by limiter
    shop: str = Query(..., description="Shopify store domain (e.g., mystore.myshopify.com)")
):
    """
    Step 1: Generate Shopify OAuth URL and redirect user.

    Rate limit: 5 requests per minute (prevent abuse)
    
    This will:
    1. Create authorization URL
    2. Redirect to Shopify for approval
    3. After approval, Shopify redirects back to /callback
    4. We create/link user account and generate JWT tokens
    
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
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def shopify_callback(
    request: Request,
    shop: str = Query(..., description="Shop domain"),
    code: str = Query(..., description="Authorization code from Shopify"),
    hmac: str = Query(..., description="HMAC signature for verification"),
    db: Session = Depends(get_db)
):
    """
    Step 2: Handle Shopify OAuth callback.
    
    After user approves, Shopify redirects here.
    We will:
    1. Verify HMAC (security check)
    2. Exchange code for access token
    3. Get shop info (including owner email)
    4. Find or create user account
    5. Link store to user
    6. Register webhooks (app/uninstalled)
    7. Generate JWT tokens
    8. Redirect to frontend with tokens
    
    Query Params:
        shop: Shopify store domain
        code: Temporary authorization code
        hmac: HMAC signature
        
    Returns:
        Redirect to frontend with tokens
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
        
        # Step 4: Get shop info (including owner email)
        print(f"📋 Fetching shop info to get owner email...")
        
        
        shopify_client = ShopifyClient(shop_domain, access_token)
        shop_info = await shopify_client.get_shop_info()
        
        shop_owner_email = shop_info.get("email")
        shop_owner_name = shop_info.get("shop_owner") or shop_info.get("name")
        
        if not shop_owner_email:
            print(f"⚠️  No email found in shop info, using default")
            shop_owner_email = f"{shop_domain.split('.')[0]}@shopify-store.com"
        
        print(f"📧 Shop owner email: {shop_owner_email}")
        
        # Step 5: Find or create user
        user = db.query(User).filter(User.email == shop_owner_email).first()
        
        if user:
            print(f"✅ User already exists: {user.email}")
        else:
            print(f"✨ Creating new user account for: {shop_owner_email}")
            
            # Generate random password (user can set their own later)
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
            db.flush()  # Get user.id
            
            print(f"✅ User created: {user.email} (ID: {user.id})")
        
        # Step 6: Encrypt access token
        print(f"🔐 Encrypting access token...")
        try:
            encrypted_token = encryption_service.encrypt(access_token)
            print(f"✅ Token encrypted successfully")
        except Exception as e:
            print(f"❌ Token encryption failed: {e}")
            raise HTTPException(
                status_code=500,
                detail="Failed to secure access token"
            )
        
        # Step 7: Check if store already exists
        existing_store = db.query(Store).filter(
            Store.shopify_store_url == shop_domain
        ).first()

        is_new_store = False
        
        if existing_store:
            print(f"♻️  Store already exists, updating...")
            # Update existing store
            existing_store.shopify_access_token = encrypted_token
            existing_store.user_id = user.id  # Link to user
            existing_store.subscription_status = "trial"
            db.commit()
            store_id = str(existing_store.id)
        else:
            print(f"✨ Creating new store record...")
            is_new_store = True
            # Create new store
            new_store = Store(
                user_id=user.id,  # Link to user
                shopify_store_url=shop_domain,
                shopify_access_token=encrypted_token,
                subscription_status="trial"
            )
            db.add(new_store)
            db.commit()
            db.refresh(new_store)
            store_id = str(new_store.id)
        
        print(f"✅ Store saved successfully!")
        print(f"   Store ID: {store_id}")
        print(f"   Domain: {shop_domain}")
        print(f"   User: {user.email}")

        # ============================================================
        # Step 7.5: Auto-register webhooks (app/uninstalled, etc.)
        # ============================================================
        try:
            webhook_manager = WebhookManager(shop_domain, access_token)
            webhook_result = await webhook_manager.register_all_webhooks()
            print(f"🔔 Webhooks registered: {webhook_result['success']}/{webhook_result['total']}")
        except Exception as e:
            print(f"⚠️  Webhook registration failed (non-blocking): {e}")
            # Don't block OAuth flow if webhook registration fails
            # Webhooks can be re-registered on next sync or manually
        
        # ✅ Send welcome email ONLY for new store connections
        if is_new_store:
            try:
                # Extract store name from URL (e.g., "my-store" from "my-store.myshopify.com")
                store_name = shop_domain.replace('.myshopify.com', '')
                
                await send_welcome_email(
                    email=user.email,
                    name=user.full_name or user.email.split('@')[0],
                    store_name=store_name
                )
                print(f"📧 Welcome email sent to {user.email} for store {store_name}")
            except Exception as e:
                print(f"⚠️  Welcome email failed (non-blocking): {e}")
                # Don't raise - email failures shouldn't block OAuth flow

        # Step 8: Generate JWT tokens for the user
        print(f"🎟️  Generating JWT tokens...")
        jwt_access_token = create_access_token(data={
            "user_id": str(user.id),
            "email": user.email
        })
        
        jwt_refresh_token = create_refresh_token(data={
            "user_id": str(user.id)
        })
        
        print(f"✅ JWT tokens generated")
        
        # Step 9: Redirect to frontend with tokens
        # TODO: Replace with your actual frontend URL
        # frontend_url = "http://localhost:3000"
        frontend_url = "http://192.168.18.100:3000"  # React/Next.js default
        
        redirect_url = (
            f"{frontend_url}/auth/callback"
            f"?access_token={jwt_access_token}"
            f"&refresh_token={jwt_refresh_token}"
            f"&store_id={store_id}"
        )
        
        print(f"🔀 Redirecting to frontend...")
        
        return RedirectResponse(url=redirect_url)
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Callback error: {e}")
        import traceback
        traceback.print_exc()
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
    
    # DECRYPT TOKEN BEFORE USE
    try:
        decrypted_token = encryption_service.decrypt(store.shopify_access_token)
        print(f"🔓 Token decrypted successfully")
    except Exception as e:
        print(f"❌ Failed to decrypt token: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to decrypt access token: {str(e)}"
        )

    # Try making a simple API call
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://{store.shopify_store_url}/admin/api/2024-01/shop.json",
                headers={
                    "X-Shopify-Access-Token": decrypted_token,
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

@router.get("/debug/check-token/{store_id}")
async def debug_check_token(
    store_id: str,
    db: Session = Depends(get_db)
):
    """Debug endpoint to check if token is properly encrypted."""
    
    store = db.query(Store).filter(Store.id == store_id).first()
    
    if not store:
        raise HTTPException(status_code=404, detail="Store not found")
    
    token = store.shopify_access_token
    
    try:
        # Try to decrypt
        decrypted = encryption_service.decrypt(token)
        
        # Check if it looks like a Shopify token
        is_shopify_token = decrypted.startswith("shpat_") or decrypted.startswith("shpca_")
        
        return {
            "store_url": store.shopify_store_url,
            "token_length_encrypted": len(token),
            "token_starts_with": token[:20] + "...",
            "decryption_successful": True,
            "decrypted_length": len(decrypted),
            "decrypted_starts_with": decrypted[:10] + "..." if len(decrypted) > 10 else decrypted,
            "looks_like_shopify_token": is_shopify_token,
            "token_format": "Valid" if is_shopify_token else "Invalid - doesn't start with shpat_ or shpca_"
        }
    except Exception as e:
        return {
            "store_url": store.shopify_store_url,
            "token_length": len(token),
            "token_starts_with": token[:20] + "...",
            "decryption_successful": False,
            "error": str(e),
            "diagnosis": "Token is not encrypted or encryption key has changed"
        }