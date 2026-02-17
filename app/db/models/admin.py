"""
app/db/models/admin.py
Admin user model.
Separate from regular users - admins manage the platform.
"""

from sqlalchemy import Column, String, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid
import enum
from app.db.session import Base


class AdminRole(str, enum.Enum):
    """Admin role levels."""
    SUPER_ADMIN = "super_admin"  # Full access
    SUPPORT = "support"  # Read-only, can help users
    ANALYST = "analyst"  # Analytics only


class Admin(Base):
    """
    Admin users - platform administrators.
    
    Separate table from User to keep concerns separated.
    """
    __tablename__ = "admins"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    
    # Profile
    full_name = Column(String(255), nullable=False)
    role = Column(SQLEnum(AdminRole, values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=AdminRole.SUPPORT)
    
    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_login_at = Column(DateTime, nullable=True)
    
    def __repr__(self):
        return f"<Admin {self.email} ({self.role})>"