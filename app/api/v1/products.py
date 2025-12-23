"""
Products API endpoints.
Handles product listing, filtering, and detail views.

Note: Database queries are handled by Dev 3.
We define the API contract and call their query functions.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Path
from typing import List, Optional, Literal
from app.models.product import ProductResponse, ProductDetail, ProductListResponse
from app.models.common import ErrorResponse

# Create router
router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=ProductListResponse)
async def list_products(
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
    limit: int = Query(50, ge=1, le=100, description="Items per page")
):
    """
    Get all products for a store with risk levels.
    
    Query parameters:
    - store_id: UUID of the store (required)
    - risk: Filter by risk level (High/Medium/Safe)
    - vendor: Filter by vendor name
    - search: Search in product title or SKU
    - page: Page number (default: 1)
    - limit: Items per page (default: 50, max: 100)
    
    Returns:
    - List of products with risk analysis
    - Pagination metadata
    
    Example:
```
    GET /api/v1/products?store_id=123&risk=High&page=1&limit=50
```
    """
    
    # TODO: This will be implemented after Dev 3 creates database query functions
    # For now, return mock data for testing
    
    # Placeholder implementation
    # In real implementation, you would call Dev 3's query function:
    # products = await db_query_products(store_id, risk, vendor, search, page, limit)
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database queries"
    )


@router.get("/{product_id}", response_model=ProductDetail)
async def get_product_detail(
    product_id: str = Path(..., description="Product UUID")
):
    """
    Get detailed information for a single product.
    
    Path parameters:
    - product_id: UUID of the product
    
    Returns:
    - Full product details including:
      - Basic info (SKU, title, vendor, stock)
      - Sales data (30-day history, averages, volatility)
      - AI classification (category, seasonality, peak months)
      - Risk analysis (days left, risk level, confidence)
    
    Errors:
    - 404: Product not found
    
    Example:
```
    GET /api/v1/products/123e4567-e89b-12d3-a456-426614174000
```
    """
    
    # TODO: Implement after Dev 3 creates database query
    # product = await db_get_product_by_id(product_id)
    # if not product:
    #     raise HTTPException(status_code=404, detail="Product not found")
    # return product
    
    raise HTTPException(
        status_code=501,
        detail="Not implemented yet - waiting for Dev 3's database queries"
    )