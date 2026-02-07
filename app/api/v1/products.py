"""
Products API endpoints.
Handles product listing, filtering, and detail views.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional, Literal
from app.models.product import ProductResponse, ProductDetail, ProductListResponse
from app.db.session import get_db
from app.db.models.product import Product
from app.services.rate_limiter import limiter
from app.config import settings
from fastapi import Request

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=ProductListResponse)
@limiter.limit(settings.RATE_LIMIT_PRODUCTS)
async def list_products(
    request: Request, # required by limiter
    store_id: str = Query(..., description="Store UUID"),
    risk: Optional[Literal["High", "Medium", "Safe"]] = Query(
        None, 
        description="Filter by risk level"
    ),
    vendor: Optional[str] = Query(None, description="Filter by vendor name"),
    search: Optional[str] = Query(
        None, 
        description="Search product title or SKU"
    ),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(50, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db)
):
    """
    Get all products for a store with risk levels.
    
    Supports filtering by risk level, vendor, and text search.
    Returns paginated results.
    """
    
    # Build base query
    query = db.query(Product).filter(Product.store_id == store_id)
    
    # Apply filters
    if risk:
        query = query.filter(Product.risk_level == risk)
    
    if vendor:
        query = query.filter(Product.vendor.ilike(f"%{vendor}%"))
    
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Product.title.ilike(search_pattern),
                Product.sku.ilike(search_pattern)
            )
        )
    
    # Get total count for pagination
    total = query.count()
    
    # Apply pagination
    offset = (page - 1) * limit
    products = query.order_by(Product.risk_level.desc()).offset(offset).limit(limit).all()
    
    # Convert to response models
    product_list = []
    for p in products:
        # Safely extract sales data
        sales_data = p.sales_data or {}
        daily_avg = float(sales_data.get('daily_avg', 0))
        days_left = float(p.days_left) if p.days_left else 0.0
        
        product_list.append(
            ProductResponse(
                id=str(p.id),
                sku=p.sku or "",
                title=p.title,
                vendor=p.vendor or "",
                current_stock=p.current_stock,
                daily_avg=daily_avg,
                days_left=days_left,
                risk_level=p.risk_level or "Safe",
                low_confidence=p.low_confidence
            )
        )
    
    return ProductListResponse(
        products=product_list,
        total=total,
        page=page,
        limit=limit
    )


@router.get("/{product_id}", response_model=ProductDetail)
@limiter.limit(settings.RATE_LIMIT_PRODUCTS)
async def get_product_detail(
    request: Request, # required by limiter
    product_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed information for a single product.
    
    Returns full product details including:
    - Basic info (SKU, title, vendor, stock)
    - Sales data (30-day history, averages, volatility)
    - AI classification (category, seasonality, peak months)
    - Risk analysis (days left, risk level, confidence)
    """
    
    # Query product
    product = db.query(Product).filter(Product.id == product_id).first()
    
    if not product:
        raise HTTPException(
            status_code=404,
            detail=f"Product with id {product_id} not found"
        )
    
    # Safely extract data
    sales_data = product.sales_data or {}
    daily_avg = float(sales_data.get('daily_avg', 0))
    days_left = float(product.days_left) if product.days_left else 0.0
    
    return ProductDetail(
        id=str(product.id),
        sku=product.sku or "",
        title=product.title,
        vendor=product.vendor or "",
        current_stock=product.current_stock,
        daily_avg=daily_avg,
        days_left=days_left,
        risk_level=product.risk_level or "Safe",
        low_confidence=product.low_confidence,
        sales_data=product.sales_data,
        ai_classification=product.ai_classification,
        created_at=product.created_at,
        last_calculated_at=product.last_calculated_at
    )