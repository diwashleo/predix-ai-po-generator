"""
Shopify API Client.
Handles all API calls to Shopify (products, orders, inventory).
"""

import httpx
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from fastapi import HTTPException


class ShopifyClient:
    """
    Client for Shopify Admin API.
    
    Handles:
    - Product fetching (with pagination)
    - Order fetching (for sales history)
    - Inventory level fetching
    - Rate limiting and error handling
    """
    
    # Shopify API version (use latest stable)
    API_VERSION = "2024-01"
    
    def __init__(self, shop_domain: str, access_token: str):
        """
        Initialize Shopify API client.
        
        Args:
            shop_domain: Store domain (e.g., "mystore.myshopify.com")
            access_token: OAuth access token
        """
        self.shop_domain = shop_domain.replace("https://", "").replace("http://", "").strip("/")
        self.access_token = access_token
        self.base_url = f"https://{self.shop_domain}/admin/api/{self.API_VERSION}"
        
        # Standard headers for all requests
        self.headers = {
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json"
        }
        
        print(f"🛍️  ShopifyClient initialized for {self.shop_domain}")
    
    async def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
        timeout: float = 30.0
    ) -> Dict:
        """
        Internal method to make HTTP requests to Shopify.
        
        Handles:
        - Error responses
        - Rate limiting (429 errors)
        - Timeouts
        
        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (e.g., "/products.json")
            params: Query parameters
            json_data: JSON body for POST/PUT
            timeout: Request timeout in seconds
            
        Returns:
            Response JSON
            
        Raises:
            HTTPException: If request fails
        """
        url = f"{self.base_url}{endpoint}"
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.request(
                    method=method,
                    url=url,
                    headers=self.headers,
                    params=params,
                    json=json_data,
                    timeout=timeout
                )
                
                # Handle rate limiting (429)
                if response.status_code == 429:
                    print(f"⚠️  Rate limited by Shopify, waiting...")
                    raise HTTPException(
                        status_code=429,
                        detail="Shopify API rate limit exceeded. Please try again later."
                    )
                
                # Handle errors
                if response.status_code >= 400:
                    print(f"❌ Shopify API error {response.status_code}: {response.text}")
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Shopify API error: {response.text}"
                    )
                
                return response.json()
                
        except httpx.TimeoutException:
            print(f"❌ Request timeout for {endpoint}")
            raise HTTPException(
                status_code=504,
                detail="Shopify API request timed out"
            )
        except httpx.RequestError as e:
            print(f"❌ Network error: {e}")
            raise HTTPException(
                status_code=503,
                detail=f"Failed to connect to Shopify: {str(e)}"
            )
    
    async def get_shop_info(self) -> Dict:
        """
        Get basic shop information.
        
        Returns:
            Shop info dict
        """
        print(f"📋 Fetching shop info...")
        
        response = await self._make_request("GET", "/shop.json")
        shop = response.get("shop", {})
        
        print(f"✅ Shop info retrieved: {shop.get('name')}")
        
        return shop
    
    async def get_products(
        self,
        limit: int = 250,
        page_info: Optional[str] = None
    ) -> Dict:
        """
        Fetch products from Shopify.
        
        Shopify limits to 250 products per request.
        Use pagination to get all products.
        
        Args:
            limit: Number of products per page (max 250)
            page_info: Pagination cursor from previous request
            
        Returns:
            Dict with products and pagination info
        """
        print(f"📦 Fetching products (limit: {limit})...")
        
        params = {"limit": min(limit, 250)}
        
        if page_info:
            params["page_info"] = page_info
        
        async with httpx.AsyncClient() as client:
            response = await client.request(
                method="GET",
                url=f"{self.base_url}/products.json",
                headers=self.headers,
                params=params,
                timeout=30.0
            )
            
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Shopify API error: {response.text}"
                )
            
            data = response.json()
            products = data.get("products", [])
            
            # Parse pagination from Link header
            link_header = response.headers.get("Link", "")
            next_page_info = self._extract_page_info(link_header)
            has_next_page = next_page_info is not None
        
        return {
            "products": products,
            "count": len(products),
            "has_next_page": has_next_page,
            "next_page_info": next_page_info
        }
    
    async def get_all_products(self) -> List[Dict]:
        """
        Fetch ALL products from Shopify (handles pagination automatically).
        
        Returns:
            List of all products
        """
        print(f"🔄 Fetching ALL products from Shopify...")
        
        all_products = []
        page_info = None
        page_count = 0
        
        while True:
            result = await self.get_products(limit=250, page_info=page_info)
            products = result["products"]
            
            all_products.extend(products)
            page_count += 1
            
            print(f"   Page {page_count}: {len(products)} products (total: {len(all_products)})")
            
            if not result["has_next_page"] or len(products) < 250:
                break
            
            page_info = result["next_page_info"]
        
        print(f"✅ Fetched {len(all_products)} products across {page_count} pages")
        
        return all_products
    
    async def get_orders(
        self,
        created_at_min: Optional[str] = None,
        created_at_max: Optional[str] = None,
        status: str = "any",
        limit: int = 250
    ) -> List[Dict]:
        """
        Fetch orders from Shopify.
        
        Used to build sales history for products.
        
        Args:
            created_at_min: ISO datetime (e.g., "2024-11-01T00:00:00-00:00")
            created_at_max: ISO datetime
            status: "open", "closed", "any" (default: "any")
            limit: Number of orders per page (max 250)
            
        Returns:
            List of orders
        """
        print(f"🛒 Fetching orders...")
        
        params = {
            "limit": min(limit, 250),
            "status": status
        }
        
        if created_at_min:
            params["created_at_min"] = created_at_min
        if created_at_max:
            params["created_at_max"] = created_at_max
        
        response = await self._make_request("GET", "/orders.json", params=params)
        orders = response.get("orders", [])
        
        print(f"✅ Retrieved {len(orders)} orders")
        
        return orders
    
    def _extract_page_info(self, link_header: str) -> Optional[str]:
        """
        Extract page_info cursor from Shopify Link header.
        """
        if not link_header or 'rel="next"' not in link_header:
            return None
        
        import re
        match = re.search(r'page_info=([^&>]+)', link_header)
        if match:
            return match.group(1)
        
        return None
    
    async def get_orders_since(self, days: int = 30) -> List[Dict]:
        """
        Fetch orders from the last N days.
        
        Args:
            days: Number of days to look back (default: 30)
            
        Returns:
            List of orders
        """
        since = (datetime.now() - timedelta(days=days)).isoformat()
        return await self.get_orders(created_at_min=since)
    
    async def get_product_by_id(self, product_id: str) -> Dict:
        """
        Fetch a single product by ID.
        
        Args:
            product_id: Shopify product ID
            
        Returns:
            Product dict
        """
        print(f"📦 Fetching product {product_id}...")
        
        response = await self._make_request("GET", f"/products/{product_id}.json")
        product = response.get("product", {})
        
        print(f"✅ Retrieved product: {product.get('title')}")
        
        return product
    
    async def get_locations(self) -> List[Dict]:
        """
        Get all locations (warehouses/stores) for this shop.
        
        Returns:
            List of locations
        """
        print(f"📍 Fetching locations...")
        
        response = await self._make_request("GET", "/locations.json")
        locations = response.get("locations", [])
        
        print(f"✅ Found {len(locations)} location(s)")
        
        return locations
    
    async def get_inventory_item(self, inventory_item_id: str) -> Dict:
        """
        Get inventory item details (includes cost).
        
        Shopify stores cost information in inventory_items, not products.
        This method fetches the cost for a specific variant.
        
        Args:
            inventory_item_id: Inventory item ID from variant
            
        Returns:
            Inventory item data with cost information
            Example: {"id": 123, "cost": "45.00", "tracked": true, ...}
        """
        try:
            response = await self._make_request(
                "GET",
                f"/inventory_items/{inventory_item_id}.json",
                timeout=10.0
            )
            return response.get("inventory_item", {})
            
        except HTTPException as e:
            if e.status_code == 404:
                print(f"⚠️  Inventory item {inventory_item_id} not found")
                return {}
            else:
                print(f"⚠️  Failed to fetch inventory item {inventory_item_id}: {e.detail}")
                return {}
        except Exception as e:
            print(f"⚠️  Unexpected error fetching inventory item {inventory_item_id}: {e}")
            return {}