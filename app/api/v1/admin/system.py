"""
app/api/v1/admin/system.py
Admin system health endpoints.
Monitor system status, errors, performance.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text  # ADD THIS IMPORT
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.db.session import get_db
from app.db.models.admin import Admin
from app.api.v1.admin.auth import get_current_admin
import psutil
import sys

router = APIRouter(prefix="/system", tags=["admin-system"])


class SystemHealth(BaseModel):
    """System health status."""
    status: str
    timestamp: datetime
    
    # Database
    database_connected: bool
    database_size_mb: Optional[float] = None
    
    # Server
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    
    # Application
    python_version: str
    uptime_seconds: Optional[float] = None


@router.get("/health", response_model=SystemHealth)
def get_system_health(
    admin: Admin = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """
    Get system health status.
    """
    # Test database connection
    try:
        result = db.execute(text("SELECT 1")).fetchone()  # ✅ FIX: Add text()
        db_connected = result is not None
    except Exception as e:
        print(f"❌ Database health check failed: {e}")
        db_connected = False
    
    # Get database size
    db_size = None
    if db_connected:
        try:
            result = db.execute(
                text("SELECT pg_database_size(current_database()) / 1024.0 / 1024.0 as size_mb")  # ✅ FIX: Add text()
            ).fetchone()
            db_size = float(result[0]) if result and result[0] else None
        except Exception as e:
            print(f"⚠️  Could not get database size: {e}")
            db_size = None
    
    # System resources
    cpu = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory().percent
    disk = psutil.disk_usage('/').percent
    
    return SystemHealth(
        status="healthy" if db_connected else "degraded",
        timestamp=datetime.utcnow(),
        database_connected=db_connected,
        database_size_mb=db_size,
        cpu_percent=cpu,
        memory_percent=memory,
        disk_percent=disk,
        python_version=sys.version,
        uptime_seconds=None  # Can add process uptime if needed
    )