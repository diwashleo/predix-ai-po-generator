from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
from typing import Optional, List
from datetime import datetime, timedelta, timezone

from app.db.models.product import Product
from app.db.models.vendor import Vendor
from app.db.models.store import Store
from app.db.models.sales_history import SalesHistory


def _calculate_product_analytics(db: Session, product: Product):
    """
    Calculate and update real analytics for a single product from sales_history.
    """
    # Last 30 days cutoff
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=30)

    sales = (
        db.query(SalesHistory)
        .filter(
            SalesHistory.product_id == product.id,
            SalesHistory.date >= cutoff_date.date()
        )
        .order_by(SalesHistory.date)
        .all()
    )

    quantities = [s.quantity_sold for s in sales]

    if not quantities:
        product.daily_avg = 0.0
        product.days_left = float('inf')
        product.risk_level = "Safe"
        product.low_confidence = 1
        product.sales_data = {"last_30_days": [], "daily_avg": 0.0}
        return

    daily_avg = sum(quantities) / len(quantities)
    product.daily_avg = round(daily_avg, 2)

    if daily_avg > 0:
        days_left = product.current_stock / daily_avg
    else:
        days_left = float('inf')

    product.days_left = round(days_left, 1)

    # Risk level logic
    if days_left < 14:
        risk = "High"
    elif days_left < 30:
        risk = "Medium"
    else:
        risk = "Safe"

    product.risk_level = risk
    product.low_confidence = 0  # We have real data now

    # Build sales_data for response
    last_30_days = [0] * 30
    for s in sales:
        days_ago = (datetime.now(timezone.utc).date() - s.date).days
        if days_ago < 30:
            last_30_days[29 - days_ago] = s.quantity_sold  # Newest at end

    product.sales_data = {
        "last_30_days": last_30_days,
        "daily_avg": product.daily_avg,
        # Optional extras
        "volatility": round(max(quantities or [0]) / (daily_avg or 1), 2) if daily_avg else 0.0
    }


def query_products(
    db: Session,
    store_id: str,
    risk: Optional[str] = None,
    vendor: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 50
) -> tuple[List[Product], int]:
    """
    Query products with filters, real-time analytics, and pagination.
    """
    query = db.query(Product).join(Store).filter(Store.id == store_id)

    if risk:
        query = query.filter(Product.risk_level == risk.capitalize())

    if vendor:
        query = query.join(Vendor).filter(Vendor.name.ilike(f"%{vendor}%"))

    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Product.title.ilike(search_pattern),
                Product.sku.ilike(search_pattern)
            )
        )

    total = query.count()

    offset = (page - 1) * limit
    products = query.order_by(desc(Product.days_left)).offset(offset).limit(limit).all()

    # Calculate real analytics for displayed products
    for product in products:
        _calculate_product_analytics(db, product)

    db.commit()  # Save calculated fields (daily_avg, days_left, risk_level, sales_data)

    return products, total


def get_product_by_id(db: Session, product_id: str) -> Optional[Product]:
    product = db.query(Product).filter(Product.id == product_id).first()
    if product:
        _calculate_product_analytics(db, product)
        db.commit()
    return product