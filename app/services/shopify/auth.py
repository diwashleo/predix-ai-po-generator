"""
app/services/shopify/auth.py
Shopify OAuth authentication service.
Handles the OAuth flow for connecting Shopify stores.
"""

import hmac
import hashlib
import httpx
from typing import Dict
from urllib.parse import urlencode, quote
from fastapi import HTTPException


class ShopifyAuth:
    """
    Handles Shopify OAuth 2.0 flow.
    
    OAuth Flow:
    1. Generate authorization URL → redirect user to Shopify
    2. User approves → Shopify redirects back with code
    3. Exchange code for access token
    4. Store token securely
    """
    
    def __init__(self, api_key: str, api_secret: str, redirect_uri: str, scopes: str):
        """
        Initialize Shopify OAuth handler.
        
        Args:
            api_key: Shopify API Key (Client ID)
            api_secret: Shopify API Secret (Client Secret)
            redirect_uri: Where Shopify redirects after authorization
            scopes: Comma-separated list of permissions (e.g., "read_products,read_orders")
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self.redirect_uri = redirect_uri
        self.scopes = scopes
        
        print(f"🔐 ShopifyAuth initialized")
        print(f"   API Key: {api_key[:10]}...")
        print(f"   Redirect URI: {redirect_uri}")
        print(f"   Scopes: {scopes}")
    
    def generate_install_url(self, shop_domain: str, state: str = None) -> str:
        """
        Generate the OAuth authorization URL.
        
        This is Step 1 of OAuth flow.
        User will be redirected to this URL to approve your app.
        
        Args:
            shop_domain: Shopify store domain (e.g., "example.myshopify.com")
            state: Random string for CSRF protection (optional but recommended)
            
        Returns:
            Full authorization URL
            
        Example:
            auth = ShopifyAuth(...)
            url = auth.generate_install_url("mystore.myshopify.com")
            # Returns: https://mystore.myshopify.com/admin/oauth/authorize?client_id=...
        """
        # Normalize shop domain (remove https://, trailing slashes, etc.)
        shop_domain = shop_domain.replace("https://", "").replace("http://", "").strip("/")
        
        # Build query parameters
        params = {
            "client_id": self.api_key,
            "scope": self.scopes,
            "redirect_uri": self.redirect_uri
        }
        
        # Add state for CSRF protection (recommended in production)
        if state:
            params["state"] = state
        
        # Construct full URL
        auth_url = f"https://{shop_domain}/admin/oauth/authorize?{urlencode(params)}"
        
        print(f"📝 Generated install URL for {shop_domain}")
        return auth_url
    
    def verify_hmac(self, query_params: Dict[str, str]) -> bool:
        """
        Verify HMAC signature from Shopify callback.
        
        This is CRITICAL for security!
        Shopify signs all callback requests to prove they're legitimate.
        
        Args:
            query_params: All query parameters from callback URL
            
        Returns:
            True if signature is valid, False otherwise
            
        Security Note:
            NEVER skip this verification in production!
            Without it, attackers could fake Shopify callbacks.
        """
        # Extract the HMAC from params
        received_hmac = query_params.get("hmac")
        
        if not received_hmac:
            print("❌ No HMAC in callback - possible attack!")
            return False
        
        # Remove HMAC from params (it shouldn't be included in verification)
        params_copy = query_params.copy()
        params_copy.pop("hmac", None)
        
        # Sort params alphabetically and create query string
        # Format: key1=value1&key2=value2
        sorted_params = "&".join(
            f"{key}={quote(str(value), safe='')}" 
            for key, value in sorted(params_copy.items())
        )
        
        # Calculate HMAC using SHA256
        calculated_hmac = hmac.new(
            self.api_secret.encode('utf-8'),
            sorted_params.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Compare HMACs (use constant-time comparison to prevent timing attacks)
        is_valid = hmac.compare_digest(calculated_hmac, received_hmac)
        
        if is_valid:
            print("✅ HMAC verification passed")
        else:
            print("❌ HMAC verification FAILED - possible attack!")
            print(f"   Expected: {calculated_hmac}")
            print(f"   Received: {received_hmac}")
        
        return is_valid
    
    async def exchange_code_for_token(self, shop_domain: str, code: str) -> str:
        """
        Exchange authorization code for permanent access token.
        
        This is Step 3 of OAuth flow.
        After user approves, Shopify gives you a temporary code.
        You exchange it for a permanent access token.
        
        Args:
            shop_domain: Shopify store domain
            code: Temporary authorization code from callback
            
        Returns:
            Permanent access token (store this securely!)
            
        Raises:
            HTTPException: If exchange fails
        """
        # Normalize shop domain
        shop_domain = shop_domain.replace("https://", "").replace("http://", "").strip("/")
        
        # Shopify token exchange endpoint
        token_url = f"https://{shop_domain}/admin/oauth/access_token"
        
        # Request body
        payload = {
            "client_id": self.api_key,
            "client_secret": self.api_secret,
            "code": code
        }
        
        print(f"🔄 Exchanging code for token from {shop_domain}...")
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    token_url,
                    json=payload,
                    timeout=10.0
                )
                
                # Check if request succeeded
                if response.status_code != 200:
                    print(f"❌ Token exchange failed: {response.status_code}")
                    print(f"   Response: {response.text}")
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Failed to exchange code for token: {response.text}"
                    )
                
                # Parse response
                data = response.json()
                access_token = data.get("access_token")
                
                if not access_token:
                    print(f"❌ No access token in response: {data}")
                    raise HTTPException(
                        status_code=500,
                        detail="No access token returned from Shopify"
                    )
                
                print(f"✅ Successfully obtained access token")
                print(f"   Token: {access_token[:10]}...{access_token[-10:]}")
                
                return access_token
                
        except httpx.RequestError as e:
            print(f"❌ Network error during token exchange: {e}")
            raise HTTPException(
                status_code=503,
                detail=f"Failed to connect to Shopify: {str(e)}"
            )
    
    def validate_shop_domain(self, shop: str) -> str:
        """
        Validate and normalize shop domain.
        
        Security measure to prevent open redirects.
        
        Args:
            shop: Shop domain from user input
            
        Returns:
            Normalized shop domain (lowercase, .myshopify.com)
            
        Raises:
            HTTPException: If domain is invalid
        """
        # Remove protocol and slashes
        shop = shop.replace("https://", "").replace("http://", "").strip("/").lower()
        
        # Must end with .myshopify.com
        if not shop.endswith(".myshopify.com"):
            # Try adding it
            if "." not in shop:
                shop = f"{shop}.myshopify.com"
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid shop domain. Must be a .myshopify.com domain"
                )
        
        # Basic validation
        if len(shop) < 15 or len(shop) > 100:  # myshop.myshopify.com = 22 chars min
            raise HTTPException(
                status_code=400,
                detail="Invalid shop domain length"
            )
        
        # Check for suspicious characters
        allowed_chars = set("abcdefghijklmnopqrstuvwxyz0123456789-.")
        if not all(c in allowed_chars for c in shop):
            raise HTTPException(
                status_code=400,
                detail="Invalid characters in shop domain"
            )
        
        return shop