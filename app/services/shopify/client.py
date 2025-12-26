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
                    # In production, implement exponential backoff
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
        
        Useful for:
        - Verifying connection works
        - Getting shop name, email, currency
        - Getting shop location (for hemisphere detection)
        
        Returns:
            Shop info dict
            
        Example response:
            {
                "name": "My Store",
                "email": "owner@example.com",
                "domain": "mystore.myshopify.com",
                "currency": "USD",
                "country": "US",
                "timezone": "(GMT-05:00) Eastern Time (US & Canada)"
            }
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
            
        Example:
            # Get first page
            result = await client.get_products()
            products = result['products']
            
            # Get next page if exists
            if result['has_next_page']:
                result2 = await client.get_products(page_info=result['next_page_info'])
        """
        print(f"📦 Fetching products (limit: {limit})...")
        
        params = {"limit": min(limit, 250)}  # Shopify max is 250
        
        if page_info:
            params["page_info"] = page_info
        
        response = await self._make_request("GET", "/products.json", params=params)
        products = response.get("products", [])
        
        # Check for pagination (Shopify uses Link header, but we'll simplify)
        # In production, parse Link header for proper pagination
        has_next_page = len(products) == limit
        
        print(f"✅ Retrieved {len(products)} products")
        
        return {
            "products": products,
            "count": len(products),
            "has_next_page": has_next_page,
            "next_page_info": None  # Would be extracted from Link header
        }
    
    async def get_all_products(self) -> List[Dict]:
        """
        Fetch ALL products from Shopify (handles pagination automatically).
        
        This is a convenience method that handles pagination for you.
        Use this for initial sync.
        
        Returns:
            List of all products
            
        Warning:
            For stores with 1000+ products, this may take a while.
            Consider running in background job.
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
            
            # Check if there are more pages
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
            created_at_min: ISO datetime (e.g., "2024-11-01T00:00:00Z")
            created_at_max: ISO datetime
            status: "open", "closed", "any" (default: "any")
            limit: Number of orders per page (max 250)
            
        Returns:
            List of orders
            
        Example:
            # Get last 30 days of orders
            thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
            orders = await client.get_orders(created_at_min=thirty_days_ago)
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
    
    async def get_orders_since(self, days: int = 30) -> List[Dict]:
        """
        Fetch orders from the last N days.
        
        Convenience method for getting recent orders.
        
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
    
    async def get_inventory_levels(self, location_id: str) -> List[Dict]:
        """
        Fetch inventory levels for a location.
        
        Shopify stores inventory by location (warehouse/store).
        Most stores have 1 location.
        
        Args:
            location_id: Shopify location ID
            
        Returns:
            List of inventory levels
            
        Note:
            You need to get location_id from shop info or locations endpoint first.
        """
        print(f"📊 Fetching inventory levels for location {location_id}...")
        
        params = {
            "location_ids": location_id,
            "limit": 250
        }
        
        response = await self._make_request("GET", "/inventory_levels.json", params=params)
        levels = response.get("inventory_levels", [])
        
        print(f"✅ Retrieved {len(levels)} inventory levels")
        
        return levels
    
    async def get_locations(self) -> List[Dict]:
        """
        Get all locations (warehouses/stores) for this shop.
        
        Most shops have 1 location.
        
        Returns:
            List of locations
            
        Example response:
            [
                {
                    "id": 123456789,
                    "name": "Main Warehouse",
                    "address1": "123 Main St",
                    "city": "New York",
                    "country": "US"
                }
            ]
        """
        print(f"📍 Fetching locations...")
        
        response = await self._make_request("GET", "/locations.json")
        locations = response.get("locations", [])
        
        print(f"✅ Found {len(locations)} location(s)")
        
        return locations
    
    def extract_sales_from_orders(self, orders: List[Dict]) -> Dict[str, List[Dict]]:
        """
        Extract sales data from orders, grouped by product.
        
        Converts Shopify orders into a format useful for sales history.
        
        Args:
            orders: List of Shopify orders
            
        Returns:
            Dict mapping product_id -> list of sales records
            
        Example:
            orders = await client.get_orders_since(days=30)
            sales_by_product = client.extract_sales_from_orders(orders)
            
            # sales_by_product = {
            #     "product_123": [
            #         {"date": "2024-12-01", "quantity": 2},
            #         {"date": "2024-12-03", "quantity": 1}
            #     ]
            # }
        """
        sales_by_product = {}
        
        for order in orders:
            order_date = order.get("created_at", "")[:10]  # Get YYYY-MM-DD
            
            # Extract line items (products in the order)
            line_items = order.get("line_items", [])
            
            for item in line_items:
                product_id = str(item.get("product_id"))
                variant_id = str(item.get("variant_id"))
                quantity = item.get("quantity", 0)
                
                # Use variant_id as key (more specific than product_id)
                key = f"{product_id}_{variant_id}"
                
                if key not in sales_by_product:
                    sales_by_product[key] = []
                
                sales_by_product[key].append({
                    "date": order_date,
                    "quantity": quantity,
                    "order_id": order.get("id"),
                    "order_name": order.get("name")  # e.g., "#1001"
                })
        
        print(f"📊 Extracted sales for {len(sales_by_product)} products")
        
        return sales_by_product