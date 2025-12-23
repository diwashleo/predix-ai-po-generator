"""
Script to insert realistic test data for Predix.
Run with: python scripts/insert_test_data.py
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4
import random

from sqlalchemy.orm import Session
from app.db.session import SessionLocal, engine
from app.db.models.store import Store
from app.db.models.vendor import Vendor
from app.db.models.product import Product
from app.db.models.sales_history import SalesHistory


def create_test_data():
    db: Session = SessionLocal()
    try:
        # 1. Create a test store
        store = Store(
            id=str(uuid4()),
            shopify_domain="test-store.myshopify.com",
            name="Winter Fashion Co",
            location="Canada",
            timezone="America/Toronto"
        )
        db.add(store)
        db.flush()  # Get ID

        print(f"Created store: {store.name} ({store.id})")

        # 2. Create vendors
        vendors = [
            Vendor(name="Northern Supplies", lead_time_days=14, moq=50),
            Vendor(name="Cozy Knits Inc", lead_time_days=21, moq=100),
            Vendor(name="Frosty Accessories", lead_time_days=10, moq=30),
        ]
        db.add_all(vendors)
        db.flush()

        print(f"Created {len(vendors)} vendors")

        # 3. Product definitions (realistic winter items)
        products_data = [
            ("WJ-001", "Classic Winter Jacket", "Northern Supplies", 45, "Seasonal"),
            ("SC-002", "Wool Scarf", "Cozy Knits Inc", 120, "Seasonal"),
            ("HT-003", "Beanie Hat", "Frosty Accessories", 200, "Seasonal"),
            ("GL-004", "Insulated Gloves", "Northern Supplies", 80, "Seasonal"),
            ("BT-005", "Snow Boots", "Northern Supplies", 30, "Seasonal"),
            ("TS-006", "Thermal Shirt", "Cozy Knits Inc", 150, "Evergreen"),
            ("SW-007", "Christmas Sweater", "Cozy Knits Inc", 60, "Seasonal"),
        ]

        products = []
        for sku, title, vendor_name, stock, seasonality in products_data:
            vendor = next(v for v in vendors if v.name == vendor_name)
            product = Product(
                id=str(uuid4()),
                store_id=store.id,
                sku=sku,
                title=title,
                vendor_id=vendor.id,
                current_stock=stock,
                risk_level="Medium",
                low_confidence=0,
            )
            db.add(product)
            products.append(product)

        db.flush()
        print(f"Created {len(products)} products")

        # 4. Generate 90 days of sales history (from Oct 1 to Dec 23, 2025)
        start_date = datetime(2025, 10, 1, tzinfo=timezone.utc)
        end_date = datetime(2025, 12, 23, tzinfo=timezone.utc)
        current = start_date

        while current <= end_date:
            for product in products:
                base_sales = {
                    "WJ-001": 3,   # Jacket
                    "SC-002": 8,   # Scarf (high volume)
                    "HT-003": 15,  # Beanie (very popular)
                    "GL-004": 5,
                    "BT-005": 2,   # Boots (low but high value)
                    "TS-006": 4,   # Thermal (steady)
                    "SW-007": 10,  # Christmas Sweater (spiking now)
                }.get(product.sku, 3)

                # Seasonal multiplier (December peak)
                if current.month == 12:
                    seasonal_multiplier = random.uniform(1.8, 2.5)
                elif current.month == 11:
                    seasonal_multiplier = random.uniform(1.3, 1.8)
                else:
                    seasonal_multiplier = 1.0

                # Weekend boost
                if current.weekday() >= 5:  # Sat/Sun
                    weekend_boost = random.uniform(1.2, 1.5)
                else:
                    weekend_boost = 1.0

                # Random variation
                variation = random.uniform(0.7, 1.4)

                quantity = max(0, int(base_sales * seasonal_multiplier * weekend_boost * variation))

                # Mark promotional spikes
                is_promo = quantity > (base_sales * 3)

                sales_record = SalesHistory(
                    id=str(uuid4()),
                    store_id=store.id,
                    product_id=product.id,
                    date=current.date(),
                    quantity_sold=quantity,
                    is_promotional=is_promo
                )
                db.add(sales_record)

            current += timedelta(days=1)

        db.commit()
        print(f"Inserted sales history from {start_date.date()} to {end_date.date()}")
        print("✅ Test data insertion complete!")

    except Exception as e:
        db.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    create_test_data()