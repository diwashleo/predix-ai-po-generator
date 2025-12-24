"""
Test database models can be created and queried.
"""

from app.db.session import SessionLocal
from app.db.models.store import Store
from app.db.models.product import Product
from app.db.models.vendor import Vendor
from app.db.models.draft import Draft
from app.db.models.sales_history import SalesHistory
from datetime import datetime, date


def test_create_store():
    """Test creating a store"""
    db = SessionLocal()
    
    try:
        store = Store(
            shopify_store_url="test-store.myshopify.com",
            shopify_access_token="test_token_123",
            store_location={"hemisphere": "Northern", "country": "US"},
            subscription_status="trial"
        )
        
        db.add(store)
        db.commit()
        db.refresh(store)
        
        print(f"✅ Created store: {store.id}")
        
        # Cleanup
        db.delete(store)
        db.commit()
        
    finally:
        db.close()


def test_create_product_with_relationships():
    """Test creating product with store relationship"""
    db = SessionLocal()
    
    try:
        # Create store first
        store = Store(
            shopify_store_url="test-store-2.myshopify.com",
            shopify_access_token="test_token_456",
            store_location={"hemisphere": "Northern", "country": "US"}
        )
        db.add(store)
        db.flush()
        
        # Create product
        product = Product(
            store_id=store.id,
            shopify_product_id="shopify_123",
            sku="TEST-001",
            title="Test Product",
            vendor="Test Vendor",
            current_stock=100,
            sales_data={"last_30_days": [5, 4, 6, 5], "daily_avg": 5.0},
            risk_level="Safe",
            low_confidence=False
        )
        db.add(product)
        db.commit()
        
        print(f"✅ Created product: {product.id}")
        print(f"   Store relationship: {product.store.shopify_store_url}")
        
        # Cleanup
        db.delete(product)
        db.delete(store)
        db.commit()
        
    finally:
        db.close()


def test_create_draft_with_all_relationships():
    """Test creating draft with product, store, and vendor"""
    db = SessionLocal()
    
    try:
        # Create store
        store = Store(
            shopify_store_url="test-store-3.myshopify.com",
            shopify_access_token="test_token_789"
        )
        db.add(store)
        db.flush()
        
        # Create vendor
        vendor = Vendor(
            store_id=store.id,
            name="Test Vendor",
            lead_time_days=14,
            moq=50
        )
        db.add(vendor)
        db.flush()
        
        # Create product
        product = Product(
            store_id=store.id,
            shopify_product_id="shopify_456",
            sku="TEST-002",
            title="Test Product 2",
            vendor="Test Vendor",
            current_stock=50
        )
        db.add(product)
        db.flush()
        
        # Create draft
        draft = Draft(
            store_id=store.id,
            product_id=product.id,
            vendor_id=vendor.id,
            suggested_qty=180,
            coverage_days=30,
            ai_reasoning={
                "base_sales": 3.2,
                "trend_factor": 1.25,
                "seasonal_factor": 2.0
            },
            status="draft"
        )
        db.add(draft)
        db.commit()
        
        print(f"✅ Created draft: {draft.id}")
        print(f"   Product: {draft.product.title}")
        print(f"   Vendor: {draft.vendor.name}")
        print(f"   Store: {draft.store.shopify_store_url}")
        
        # Cleanup
        db.delete(draft)
        db.delete(product)
        db.delete(vendor)
        db.delete(store)
        db.commit()
        
    finally:
        db.close()


def test_sales_history():
    """Test creating sales history"""
    db = SessionLocal()
    
    try:
        # Create store and product
        store = Store(
            shopify_store_url="test-store-4.myshopify.com",
            shopify_access_token="test_token_000"
        )
        db.add(store)
        db.flush()
        
        product = Product(
            store_id=store.id,
            shopify_product_id="shopify_789",
            sku="TEST-003",
            title="Test Product 3",
            current_stock=100
        )
        db.add(product)
        db.flush()
        
        # Create sales history
        history = SalesHistory(
            store_id=store.id,
            product_id=product.id,
            date=date.today(),
            quantity_sold=5,
            is_promotional=False
        )
        db.add(history)
        db.commit()
        
        print(f"✅ Created sales history: {history.id}")
        print(f"   Product: {history.product.title}")
        print(f"   Date: {history.date}")
        print(f"   Quantity: {history.quantity_sold}")
        
        # Cleanup
        db.delete(history)
        db.delete(product)
        db.delete(store)
        db.commit()
        
    finally:
        db.close()


if __name__ == "__main__":
    print("\n" + "="*60)
    print("Testing Database Models...")
    print("="*60 + "\n")
    
    test_create_store()
    test_create_product_with_relationships()
    test_create_draft_with_all_relationships()
    test_sales_history()
    
    print("\n" + "="*60)
    print("✅ All database model tests passed!")
    print("="*60)