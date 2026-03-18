"""
app/api/v1/dashboard.py
Dashboard API endpoints.
Provides pre-calculated summary metrics for the frontend dashboard.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import UUID4, BaseModel
from typing import Optional
from app.db.session import get_db
from app.db.models.store import Store
from app.db.models.user import User
from app.api.dependencies.auth import get_current_user
from app.services.dashboard_service import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class DashboardSummaryResponse(BaseModel):
    """Response model for dashboard summary."""
    total_products: int
    high_risk_count: int
    medium_risk_count: int
    safe_count: int
    revenue_at_risk: float
    active_drafts: int
    last_sync_at: Optional[str] = None


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    store_id: UUID4 = Query(..., description="Store UUID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get dashboard summary metrics for a store.
    
    Returns:
        - Product counts by risk level (High, Medium, Safe)
        - Estimated revenue at risk from high-risk products
        - Number of active vendor drafts
        - Last sync timestamp
    
    Query params:
        store_id: Store UUID (required)
    """
    # SECURITY CHECK
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == current_user.id
    ).first()
    
    if not store:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Store not found or you don't have permission."
        )
    
    service = DashboardService(db)
    summary = service.get_summary(str(store_id))
    
    return summary