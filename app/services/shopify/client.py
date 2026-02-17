"""
app/services/shopify/client.py
Shopify GraphQL Admin API Client.

MIGRATED FROM REST TO GRAPHQL (Shopify App Store requirement).

Handles all API calls to Shopify via GraphQL:
- Product fetching (with cursor-based pagination)
- Order fetching (for sales history)
- Inventory data (unitCost included in product queries)
- Shop info and locations
- Rate limiting and error handling

Key changes from REST:
- Single endpoint: /admin/api/{version}/graphql.json
- Always POST requests
- Cursor-based pagination (pageInfo.endCursor)
- Global IDs (gid://shopify/Product/123) - converted automatically
- Cost-based rate limiting instead of call-count
- unitCost fetched inline with products (no separate inventory_item calls)
"""

import httpx
import re
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from fastapi import HTTPException


# ============================================================
# GID HELPERS
# ============================================================

def gid_to_numeric(gid: str) -> str:
    """
    Extract numeric ID from Shopify Global ID.

    Args:
        gid: Shopify GID (e.g., "gid://shopify/Product/12345")

    Returns:
        Numeric ID string (e.g., "12345")

    Example:
        gid_to_numeric("gid://shopify/Product/12345") → "12345"
        gid_to_numeric("12345") → "12345"  (passthrough if already numeric)
    """
    if not gid:
        return ""
    if gid.startswith("gid://"):
        return gid.split("/")[-1]
    return str(gid)


def numeric_to_gid(resource_type: str, numeric_id: str) -> str:
    """
    Build Shopify Global ID from numeric ID.

    Args:
        resource_type: Shopify resource (e.g., "Product", "Order", "InventoryItem")
        numeric_id: Plain numeric ID (e.g., "12345")

    Returns:
        Full GID string (e.g., "gid://shopify/Product/12345")

    Example:
        numeric_to_gid("Product", "12345") → "gid://shopify/Product/12345"
    """
    numeric_id = str(numeric_id)

    # Already a GID? Return as-is
    if numeric_id.startswith("gid://"):
        return numeric_id

    return f"gid://shopify/{resource_type}/{numeric_id}"


# ============================================================
# GRAPHQL QUERIES
# ============================================================

SHOP_INFO_QUERY = """
query ShopInfo {
    shop {
        name
        email
        myshopifyDomain
        currencyCode
        ianaTimezone
        billingAddress {
            address1
            city
            province
            country
            countryCodeV2
            latitude
            longitude
        }
    }
}
"""

PRODUCTS_QUERY = """
query GetProducts($first: Int!, $after: String) {
    products(first: $first, after: $after) {
        edges {
            node {
                id
                title
                vendor
                tags
                bodyHtml
                productType
                status
                variants(first: 10) {
                    edges {
                        node {
                            id
                            sku
                            price
                            inventoryQuantity
                            inventoryItem {
                                id
                                unitCost {
                                    amount
                                    currencyCode
                                }
                            }
                        }
                    }
                }
            }
        }
        pageInfo {
            hasNextPage
            endCursor
        }
    }
}
"""

PRODUCT_BY_ID_QUERY = """
query GetProduct($id: ID!) {
    product(id: $id) {
        id
        title
        vendor
        tags
        bodyHtml
        productType
        status
        variants(first: 100) {
            edges {
                node {
                    id
                    sku
                    price
                    inventoryQuantity
                    inventoryItem {
                        id
                        unitCost {
                            amount
                            currencyCode
                        }
                    }
                }
            }
        }
    }
}
"""

ORDERS_QUERY = """
query GetOrders($first: Int!, $after: String, $query: String) {
    orders(first: $first, after: $after, query: $query) {
        edges {
            node {
                id
                name
                createdAt
                currencyCode
                lineItems(first: 50) {
                    edges {
                        node {
                            quantity
                            sku
                            originalUnitPriceSet {
                                shopMoney {
                                    amount
                                    currencyCode
                                }
                            }
                            variant {
                                id
                            }
                            product {
                                id
                            }
                        }
                    }
                }
            }
        }
        pageInfo {
            hasNextPage
            endCursor
        }
    }
}
"""

LOCATIONS_QUERY = """
query GetLocations($first: Int!) {
    locations(first: $first) {
        edges {
            node {
                id
                name
                isActive
                address {
                    address1
                    address2
                    city
                    province
                    country
                    countryCode
                    zip
                    phone
                }
            }
        }
    }
}
"""

INVENTORY_ITEM_QUERY = """
query GetInventoryItem($id: ID!) {
    inventoryItem(id: $id) {
        id
        sku
        tracked
        unitCost {
            amount
            currencyCode
        }
    }
}
"""


# ============================================================
# SHOPIFY GRAPHQL CLIENT
# ============================================================

class ShopifyClient:
    """
    Client for Shopify Admin GraphQL API.

    Handles:
    - Product fetching (with cursor-based pagination)
    - Order fetching (for sales history)
    - Inventory data (unitCost included inline)
    - Shop info and locations
    - GraphQL error handling
    - Rate limiting (cost-based)

    Migration Notes (REST → GraphQL):
    - All queries go to single /graphql.json endpoint
    - Pagination uses cursors (endCursor) instead of Link headers
    - IDs are Global IDs (gid://shopify/Product/123) - converted automatically
    - unitCost is fetched inline with products (no separate API call needed)
    - Response format is transformed to match previous REST format for backward compatibility
    """

    # Shopify API version - use a stable recent version
    API_VERSION = "2025-10"

    def __init__(self, shop_domain: str, access_token: str):
        """
        Initialize Shopify GraphQL client.

        Args:
            shop_domain: Store domain (e.g., "mystore.myshopify.com")
            access_token: OAuth access token (already decrypted)
        """
        self.shop_domain = shop_domain.replace("https://", "").replace("http://", "").strip("/")
        self.access_token = access_token
        self.graphql_url = f"https://{self.shop_domain}/admin/api/{self.API_VERSION}/graphql.json"

        # Standard headers for all GraphQL requests
        self.headers = {
            "X-Shopify-Access-Token": access_token,
            "Content-Type": "application/json"
        }

        print(f"🛍️  ShopifyClient (GraphQL) initialized for {self.shop_domain}")
        print(f"   API Version: {self.API_VERSION}")
        print(f"   Endpoint: {self.graphql_url}")

    # ============================================================
    # CORE GRAPHQL REQUEST METHOD
    # ============================================================

    async def _graphql_request(
        self,
        query: str,
        variables: Optional[Dict] = None,
        timeout: float = 30.0
    ) -> Dict:
        """
        Execute a GraphQL query against Shopify Admin API.

        This is the single method all other methods use.
        Handles errors, rate limiting, and response parsing.

        Args:
            query: GraphQL query string
            variables: Query variables (optional)
            timeout: Request timeout in seconds

        Returns:
            The "data" portion of the GraphQL response

        Raises:
            HTTPException: If request fails or GraphQL returns errors
        """
        payload = {"query": query}
        if variables:
            payload["variables"] = variables

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.graphql_url,
                    headers=self.headers,
                    json=payload,
                    timeout=timeout
                )

                # Handle HTTP-level errors
                if response.status_code == 429:
                    print(f"⚠️  Rate limited by Shopify GraphQL API")
                    raise HTTPException(
                        status_code=429,
                        detail="Shopify API rate limit exceeded. Please try again later."
                    )

                if response.status_code == 401:
                    print(f"❌ Shopify authentication failed (401)")
                    raise HTTPException(
                        status_code=401,
                        detail="Shopify access token is invalid or expired. Please reconnect your store."
                    )

                if response.status_code >= 400:
                    print(f"❌ Shopify HTTP error {response.status_code}: {response.text}")
                    raise HTTPException(
                        status_code=response.status_code,
                        detail=f"Shopify API error: {response.text}"
                    )

                result = response.json()

                # Handle GraphQL-level errors
                # (Shopify returns 200 OK even for GraphQL errors)
                if "errors" in result and result["errors"]:
                    errors = result["errors"]
                    error_messages = [e.get("message", str(e)) for e in errors]
                    combined = "; ".join(error_messages)

                    # Check for throttled (rate limited) error
                    if any("throttled" in msg.lower() for msg in error_messages):
                        print(f"⚠️  GraphQL query throttled: {combined}")
                        raise HTTPException(
                            status_code=429,
                            detail="Shopify API rate limit exceeded (throttled). Please try again later."
                        )

                    # Check for access denied errors
                    if any("access denied" in msg.lower() for msg in error_messages):
                        print(f"❌ GraphQL access denied: {combined}")
                        raise HTTPException(
                            status_code=403,
                            detail=f"Shopify access denied. Check your app's API scopes. Error: {combined}"
                        )

                    print(f"❌ GraphQL errors: {combined}")
                    raise HTTPException(
                        status_code=400,
                        detail=f"Shopify GraphQL error: {combined}"
                    )

                # Return the data portion
                data = result.get("data")
                if data is None:
                    print(f"❌ No data in GraphQL response: {result}")
                    raise HTTPException(
                        status_code=500,
                        detail="Shopify returned empty response"
                    )

                return data

        except httpx.TimeoutException:
            print(f"❌ GraphQL request timeout")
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

    # ============================================================
    # SHOP INFO
    # ============================================================

    async def get_shop_info(self) -> Dict:
        """
        Get basic shop information.

        Returns:
            Shop info dict with keys matching the previous REST format:
            - name, email, domain, myshopify_domain
            - country_name, country_code, city, province
            - iana_timezone, currency

        Note: Response is transformed from GraphQL format to match
        the REST format that sync.py and auth.py expect.
        """
        print(f"📋 Fetching shop info (GraphQL)...")

        data = await self._graphql_request(SHOP_INFO_QUERY)
        shop = data.get("shop", {})
        billing = shop.get("billingAddress") or {}

        # Transform to REST-compatible format
        # (so sync_store_location and auth.py don't need changes)
        result = {
            "name": shop.get("name"),
            "email": shop.get("email"),
            "domain": shop.get("myshopifyDomain", ""),
            "myshopify_domain": shop.get("myshopifyDomain", ""),
            "country_name": billing.get("country", ""),
            "country_code": billing.get("countryCodeV2", "US"),
            "city": billing.get("city", ""),
            "province": billing.get("province", ""),
            "iana_timezone": shop.get("ianaTimezone", "America/New_York"),
            "currency": shop.get("currencyCode", "USD"),
        }

        print(f"✅ Shop info retrieved: {result['name']}")

        return result

    # ============================================================
    # PRODUCTS
    # ============================================================

    async def get_products(
        self,
        limit: int = 250,
        after: Optional[str] = None
    ) -> Dict:
        """
        Fetch one page of products from Shopify.

        Uses cursor-based pagination.

        Args:
            limit: Number of products per page (max 250)
            after: Cursor from previous page (endCursor)

        Returns:
            Dict with:
            - products: List of product dicts (REST-compatible format)
            - count: Number of products in this page
            - has_next_page: Whether more pages exist
            - next_page_info: Cursor for next page (or None)
        """
        print(f"📦 Fetching products (GraphQL, limit: {limit})...")

        variables = {"first": min(limit, 250)}
        if after:
            variables["after"] = after

        data = await self._graphql_request(PRODUCTS_QUERY, variables)
        products_data = data.get("products", {})
        edges = products_data.get("edges", [])
        page_info = products_data.get("pageInfo", {})

        # Transform each product from GraphQL to REST-compatible format
        products = [self._transform_product(edge["node"]) for edge in edges]

        has_next_page = page_info.get("hasNextPage", False)
        end_cursor = page_info.get("endCursor") if has_next_page else None

        return {
            "products": products,
            "count": len(products),
            "has_next_page": has_next_page,
            "next_page_info": end_cursor
        }

    async def get_all_products(self) -> List[Dict]:
        """
        Fetch ALL products from Shopify (handles pagination automatically).

        Returns:
            List of all products in REST-compatible format
        """
        print(f"🔄 Fetching ALL products from Shopify (GraphQL)...")

        all_products = []
        cursor = None
        page_count = 0

        while True:
            result = await self.get_products(limit=250, after=cursor)
            products = result["products"]

            all_products.extend(products)
            page_count += 1

            print(f"   Page {page_count}: {len(products)} products (total: {len(all_products)})")

            if not result["has_next_page"]:
                break

            cursor = result["next_page_info"]

        print(f"✅ Fetched {len(all_products)} products across {page_count} pages")

        return all_products

    async def get_product_by_id(self, product_id: str) -> Dict:
        """
        Fetch a single product by its ID.

        Args:
            product_id: Shopify product ID (numeric or GID)

        Returns:
            Product dict in REST-compatible format
        """
        gid = numeric_to_gid("Product", product_id)

        print(f"📦 Fetching product {product_id} (GraphQL)...")

        data = await self._graphql_request(PRODUCT_BY_ID_QUERY, {"id": gid})
        product_node = data.get("product")

        if not product_node:
            print(f"❌ Product {product_id} not found")
            raise HTTPException(
                status_code=404,
                detail=f"Product {product_id} not found"
            )

        product = self._transform_product(product_node)

        print(f"✅ Retrieved product: {product.get('title')}")

        return product

    # ============================================================
    # ORDERS
    # ============================================================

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
            created_at_min: ISO datetime string (e.g., "2025-01-01T00:00:00-00:00")
            created_at_max: ISO datetime string
            status: "open", "closed", "any" (default: "any")
            limit: Number of orders per page (max 250)

        Returns:
            List of orders in REST-compatible format
        """
        print(f"🛒 Fetching orders (GraphQL)...")

        # Build Shopify search query string
        query_parts = []
        if created_at_min:
            # Shopify GraphQL query filter format
            date_str = created_at_min.split("T")[0] if "T" in created_at_min else created_at_min
            query_parts.append(f"created_at:>={date_str}")
        if created_at_max:
            date_str = created_at_max.split("T")[0] if "T" in created_at_max else created_at_max
            query_parts.append(f"created_at:<={date_str}")
        if status and status != "any":
            query_parts.append(f"status:{status}")

        query_string = " AND ".join(query_parts) if query_parts else None

        # Fetch all pages of orders
        all_orders = []
        cursor = None

        while True:
            variables = {"first": min(limit, 250)}
            if cursor:
                variables["after"] = cursor
            if query_string:
                variables["query"] = query_string

            data = await self._graphql_request(ORDERS_QUERY, variables)
            orders_data = data.get("orders", {})
            edges = orders_data.get("edges", [])
            page_info = orders_data.get("pageInfo", {})

            # Transform each order from GraphQL to REST-compatible format
            orders = [self._transform_order(edge["node"]) for edge in edges]
            all_orders.extend(orders)

            if not page_info.get("hasNextPage", False):
                break

            cursor = page_info.get("endCursor")

        print(f"✅ Retrieved {len(all_orders)} orders")

        return all_orders

    async def get_orders_since(self, days: int = 30) -> List[Dict]:
        """
        Fetch orders from the last N days.

        Args:
            days: Number of days to look back (default: 30)

        Returns:
            List of orders in REST-compatible format
        """
        since = (datetime.now() - timedelta(days=days)).isoformat()
        return await self.get_orders(created_at_min=since)

    # ============================================================
    # LOCATIONS
    # ============================================================

    async def get_locations(self) -> List[Dict]:
        """
        Get all locations (warehouses/stores) for this shop.

        Returns:
            List of locations in REST-compatible format
        """
        print(f"📍 Fetching locations (GraphQL)...")

        data = await self._graphql_request(LOCATIONS_QUERY, {"first": 50})
        locations_data = data.get("locations", {})
        edges = locations_data.get("edges", [])

        locations = []
        for edge in edges:
            node = edge["node"]
            address = node.get("address") or {}
            locations.append({
                "id": gid_to_numeric(node.get("id", "")),
                "name": node.get("name"),
                "active": node.get("isActive", True),
                "address1": address.get("address1"),
                "address2": address.get("address2"),
                "city": address.get("city"),
                "province": address.get("province"),
                "country": address.get("country"),
                "country_code": address.get("countryCode"),
                "zip": address.get("zip"),
                "phone": address.get("phone"),
            })

        print(f"✅ Found {len(locations)} location(s)")

        return locations

    # ============================================================
    # INVENTORY ITEMS (kept for backward compatibility)
    # ============================================================

    async def get_inventory_item(self, inventory_item_id: str) -> Dict:
        """
        Get inventory item details (includes cost).

        NOTE: In the GraphQL migration, unitCost is now fetched inline
        with products in get_products()/get_all_products(). This method
        is kept for backward compatibility (e.g., product_refresh.py)
        but is rarely needed.

        Args:
            inventory_item_id: Inventory item ID (numeric or GID)

        Returns:
            Inventory item data in REST-compatible format
            Example: {"id": "123", "cost": "45.00", "tracked": true, "sku": "WJ-001"}
        """
        gid = numeric_to_gid("InventoryItem", inventory_item_id)

        try:
            data = await self._graphql_request(INVENTORY_ITEM_QUERY, {"id": gid})
            item = data.get("inventoryItem", {})

            if not item:
                print(f"⚠️  Inventory item {inventory_item_id} not found")
                return {}

            unit_cost = item.get("unitCost") or {}

            return {
                "id": gid_to_numeric(item.get("id", "")),
                "cost": unit_cost.get("amount"),
                "tracked": item.get("tracked", False),
                "sku": item.get("sku"),
            }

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

    # ============================================================
    # RESPONSE TRANSFORMERS
    # ============================================================
    # These convert GraphQL response format → REST-compatible format
    # so that sync.py, product_refresh.py, etc. don't need changes.

    def _transform_product(self, node: Dict) -> Dict:
        """
        Transform a GraphQL Product node to REST-compatible format.

        GraphQL returns:
            { "id": "gid://shopify/Product/123", "title": "...", "variants": { "edges": [...] } }

        We transform to:
            { "id": "123", "title": "...", "variants": [{ "id": "456", ... }] }

        This matches the format that sync_products() in sync.py expects.
        """
        # Extract tags - GraphQL returns tags as a list directly
        tags = node.get("tags", [])
        if isinstance(tags, list):
            tags_str = ",".join(tags)
        else:
            tags_str = str(tags) if tags else ""

        # Transform variants
        variants_edges = node.get("variants", {}).get("edges", [])
        variants = []
        for vedge in variants_edges:
            vnode = vedge["node"]
            inv_item = vnode.get("inventoryItem") or {}
            unit_cost = inv_item.get("unitCost") or {}

            variants.append({
                "id": gid_to_numeric(vnode.get("id", "")),
                "sku": vnode.get("sku"),
                "price": vnode.get("price"),
                "inventory_quantity": vnode.get("inventoryQuantity", 0),
                "inventory_item_id": gid_to_numeric(inv_item.get("id", "")),
                # NEW: unitCost included inline (no separate API call!)
                "_unit_cost": unit_cost.get("amount"),
                "_unit_cost_currency": unit_cost.get("currencyCode"),
            })

        return {
            "id": gid_to_numeric(node.get("id", "")),
            "title": node.get("title"),
            "vendor": node.get("vendor"),
            "tags": tags_str,
            "body_html": node.get("bodyHtml", ""),
            "product_type": node.get("productType", ""),
            "status": node.get("status", ""),
            "variants": variants,
            # Currency from variants (fallback)
            "currency": variants[0].get("_unit_cost_currency", "USD") if variants else "USD",
        }

    def _transform_order(self, node: Dict) -> Dict:
        """
        Transform a GraphQL Order node to REST-compatible format.

        GraphQL returns:
            { "id": "gid://shopify/Order/123", "lineItems": { "edges": [...] } }

        We transform to:
            { "id": "123", "line_items": [{ "product_id": "456", ... }] }

        This matches the format that sync_orders() in sync.py expects.
        """
        # Transform line items
        line_items_edges = node.get("lineItems", {}).get("edges", [])
        line_items = []
        for ledge in line_items_edges:
            lnode = ledge["node"]

            # Extract product ID from nested product object
            product_obj = lnode.get("product") or {}
            product_id = gid_to_numeric(product_obj.get("id", "")) if product_obj else None

            # Extract variant ID
            variant_obj = lnode.get("variant") or {}
            variant_id = gid_to_numeric(variant_obj.get("id", "")) if variant_obj else None

            # Extract price from originalUnitPriceSet
            price_set = lnode.get("originalUnitPriceSet") or {}
            shop_money = price_set.get("shopMoney") or {}
            price = shop_money.get("amount")

            line_items.append({
                "product_id": product_id,
                "variant_id": variant_id,
                "quantity": lnode.get("quantity", 1),
                "sku": lnode.get("sku"),
                "price": price,
            })

        return {
            "id": gid_to_numeric(node.get("id", "")),
            "name": node.get("name", ""),
            "created_at": node.get("createdAt", ""),
            "currency": node.get("currencyCode", "USD"),
            "line_items": line_items,
        }