"""
Seed test data for testing API endpoints.
"""

from app.db.session import SessionLocal
from app.db.models.store import Store
from app.db.models.product import Product
from datetime import datetime


def seed_test_data():
    """Create test store and products"""
    db = SessionLocal()
    
    try:
        # Create test store
        store = Store(
            shopify_store_url="test-store.myshopify.com",
            shopify_access_token="test_token",
            store_location={"hemisphere": "Northern", "country": "US"},
            subscription_status="active"
        )
        db.add(store)
        db.flush()
        
        print(f"✅ Created test store: {store.id}")
        
        # Create test products
        products = [
            Product(
                store_id=store.id,
                shopify_product_id="shopify_001",
                sku="WJ-001",
                title="Winter Jacket - Large",
                vendor="SupplyCo",
                current_stock=23,
                sales_data={
                    "last_30_days": [3,2,4,3,2,3,4,5,4,6,7,8,9,7,8,9,10,8,9,11,10,9,8,7,6,5,4,3,2,1],
                    "daily_avg": 5.8,
                    "last_7_avg": 4.0,
                    "volatility": 0.42
                },
                ai_classification={
                    "category": "Apparel",
                    "subcategory": "Outerwear",
                    "seasonality": "Seasonal",
                    "peak_months": [10,11,12,1,2],
                    "confidence": 0.95
                },
                days_left=4.0,
                risk_level="High",
                low_confidence=False
            ),
            Product(
                store_id=store.id,
                shopify_product_id="shopify_002",
                sku="PC-001",
                title="iPhone 15 Case - Clear",
                vendor="TechCorp",
                current_stock=145,
                sales_data={
                    "last_30_days": [8]*30,
                    "daily_avg": 8.0,
                    "last_7_avg": 8.0,
                    "volatility": 0.1
                },
                ai_classification={
                    "category": "Electronics",
                    "subcategory": "Accessories",
                    "seasonality": "Evergreen",
                    "peak_months": [],
                    "confidence": 0.92
                },
                days_left=18.1,
                risk_level="Safe",
                low_confidence=False
            ),
        ]
        
        for product in products:
            db.add(product)
        
        db.commit()
        
        print(f"✅ Created {len(products)} test products")
        print(f"\nTest Store ID: {store.id}")
        print("\nYou can now test the API endpoints!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    seed_test_data()