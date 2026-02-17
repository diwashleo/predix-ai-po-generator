"""
app/api/v1/shopify_test.py
Test endpoints for Shopify API.
These are temporary endpoints to verify Shopify integration works.
Remove or protect these in production!
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models.store import Store
from app.db.models.user import User
from app.api.dependencies.auth import get_current_user
from app.services.shopify.client import ShopifyClient
from app.services.encryption import encryption_service
from datetime import datetime

router = APIRouter(prefix="/test/shopify", tags=["shopify-test"])

@router.get("/{store_id}/shop-info")
async def test_get_shop_info(
    store_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Test: Get shop information.
    
    Verifies:
    - Access token works
    - API connection successful
    - Can retrieve basic shop data
    """
    print(f"\n🧪 TEST: Get shop info for store {store_id}")
    
    # Security check
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # SECURITY FIX: DECRYPT TOKEN BEFORE USE
    try:
        decrypted_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to decrypt access token: {str(e)}"
        )

    # Create client
    client = ShopifyClient(
        shop_domain=store.shopify_store_url,
        access_token=decrypted_token
    )
    
    # Fetch shop info
    shop_info = await client.get_shop_info()
    
    return {
        "success": True,
        "shop_info": {
            "name": shop_info.get("name"),
            "email": shop_info.get("email"),
            "domain": shop_info.get("domain"),
            "currency": shop_info.get("currency"),
            "country": shop_info.get("country_name"),
            "timezone": shop_info.get("iana_timezone")
        }
    }


@router.get("/{store_id}/products")
async def test_get_products(
    store_id: str,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Test: Fetch products from Shopify.
    
    Returns first N products to verify API works.
    """
    print(f"\n🧪 TEST: Get products for store {store_id} (limit: {limit})")
    
    # Security check
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # SECURITY FIX: DECRYPT TOKEN BEFORE USE
    try:
        decrypted_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to decrypt access token: {str(e)}"
        )

    # Create client
    client = ShopifyClient(
        shop_domain=store.shopify_store_url,
        access_token=decrypted_token
    )
    
    # Fetch products
    result = await client.get_products(limit=limit)
    products = result["products"]
    
    # Simplify response
    simplified_products = []
    for p in products:
        simplified_products.append({
            "id": p.get("id"),
            "title": p.get("title"),
            "vendor": p.get("vendor"),
            "product_type": p.get("product_type"),
            "variants_count": len(p.get("variants", [])),
            "first_variant": {
                "id": p["variants"][0].get("id") if p.get("variants") else None,
                "sku": p["variants"][0].get("sku") if p.get("variants") else None,
                "price": p["variants"][0].get("price") if p.get("variants") else None,
                "inventory_quantity": p["variants"][0].get("inventory_quantity") if p.get("variants") else 0
            } if p.get("variants") else None
        })
    
    return {
        "success": True,
        "count": len(simplified_products),
        "products": simplified_products
    }


@router.get("/{store_id}/orders")
async def test_get_orders(
    store_id: str,
    days: int = 30,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Test: Fetch recent orders from Shopify.
    
    Returns last N days of orders to verify sales data can be fetched.
    """
    print(f"\n🧪 TEST: Get orders for store {store_id} (last {days} days, limit: {limit})")
    
    # Security check
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied")

    # SECURITY FIX: DECRYPT TOKEN BEFORE USE
    try:
        decrypted_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to decrypt access token: {str(e)}"
        )

    # Create client
    client = ShopifyClient(
        shop_domain=store.shopify_store_url,
        access_token=decrypted_token
    )
    
    # Fetch orders
    orders = await client.get_orders_since(days=days)
    
    # Limit for testing
    orders = orders[:limit]
    
    # Simplify response
    simplified_orders = []
    for o in orders:
        simplified_orders.append({
            "id": o.get("id"),
            "name": o.get("name"),  # e.g., "#1001"
            "created_at": o.get("created_at"),
            "total_price": o.get("total_price"),
            "line_items_count": len(o.get("line_items", [])),
            "items": [
                {
                    "product_id": item.get("product_id"),
                    "variant_id": item.get("variant_id"),
                    "title": item.get("title"),
                    "quantity": item.get("quantity"),
                    "price": item.get("price")
                }
                for item in o.get("line_items", [])
            ]
        })
    
    return {
        "success": True,
        "count": len(simplified_orders),
        "orders": simplified_orders
    }


@router.get("/{store_id}/sales-data")
async def test_extract_sales_data(
    store_id: str,
    days: int = Query(30, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Test: Extract sales data from orders.
    
    Shows how orders are converted to daily sales per product.
    """
    print(f"\n🧪 TEST: Extract sales data for store {store_id} (last {days} days)")

    # Security check
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied")

    # SECURITY FIX: DECRYPT TOKEN BEFORE USE
    try:
        decrypted_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to decrypt access token: {str(e)}"
        )

    # Create client
    client = ShopifyClient(
        shop_domain=store.shopify_store_url,
        access_token=decrypted_token
    )
    
    # Fetch orders
    orders = await client.get_orders_since(days=days)
    
    # Extract sales data manually (since the method doesn't exist)
    sales_by_product = {}
    
    for order in orders:
        order_date_str = order.get('created_at', '')
        try:
            order_date = datetime.fromisoformat(order_date_str.replace('Z', '+00:00')).date()
        except:
            order_date = datetime.now().date()
        
        for line_item in order.get('line_items', []):
            product_id = str(line_item.get('product_id'))
            variant_id = str(line_item.get('variant_id'))
            product_key = f"{product_id}_{variant_id}"
            quantity = line_item.get('quantity', 1)
            
            try:
                price = float(line_item.get('price', 0))
            except (ValueError, TypeError):
                price = 0.0
            
            if product_key not in sales_by_product:
                sales_by_product[product_key] = {
                    'product_id': product_id,
                    'variant_id': variant_id,
                    'title': line_item.get('title', 'Unknown'),
                    'total_quantity': 0,
                    'total_revenue': 0,
                    'order_count': 0,
                    'sales': []
                }
            
            sales_by_product[product_key]['total_quantity'] += quantity
            sales_by_product[product_key]['total_revenue'] += quantity * price
            sales_by_product[product_key]['order_count'] += 1
            sales_by_product[product_key]['sales'].append({
                'date': str(order_date),
                'quantity': quantity,
                'price': price,
                'order_id': order.get('id')
            })
    
    # Convert to readable format
    sales_summary = []
    for product_key, data in sales_by_product.items():
        sales_summary.append({
            "product_key": product_key,
            "product_id": data['product_id'],
            "variant_id": data['variant_id'],
            "title": data['title'],
            "total_orders": data['order_count'],
            "total_quantity_sold": data['total_quantity'],
            "total_revenue": round(data['total_revenue'], 2),
            "recent_sales": data['sales'][:5]  # Show first 5 sales for testing
        })
    
    # Sort by most sold
    sales_summary.sort(key=lambda x: x["total_quantity_sold"], reverse=True)
    
    return {
        "success": True,
        "total_orders": len(orders),
        "products_with_sales": len(sales_summary),
        "top_products": sales_summary[:10]  # Top 10 sellers
    }


@router.get("/{store_id}/locations")
async def test_get_locations(
    store_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Test: Get store locations.
    
    Shows warehouse/location info (needed for inventory).
    """

    # Security check
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(status_code=403, detail="Access denied")

    print(f"\n🧪 TEST: Get locations for store {store_id}")

    # SECURITY FIX: DECRYPT TOKEN BEFORE USE
    try:
        decrypted_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to decrypt access token: {str(e)}"
        )

    # Create client
    client = ShopifyClient(
        shop_domain=store.shopify_store_url,
        access_token=decrypted_token
    )
    
    # Fetch locations
    locations = await client.get_locations()
    
    # Simplify response
    simplified_locations = []
    for loc in locations:
        simplified_locations.append({
            "id": loc.get("id"),
            "name": loc.get("name"),
            "address": loc.get("address1"),
            "city": loc.get("city"),
            "country": loc.get("country_code"),
            "active": loc.get("active")
        })
    
    return {
        "success": True,
        "count": len(simplified_locations),
        "locations": simplified_locations
    }