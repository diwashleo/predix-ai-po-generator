"""
Draft (Reorder) database model.
Represents a reorder suggestion with AI reasoning.
"""

from sqlalchemy import Column, String, Integer, DateTime, JSON, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class Draft(Base):
    """
    Reorder draft model.
    Contains AI-suggested quantity with full reasoning.
    """
    __tablename__ = "drafts"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign keys
    store_id = Column(
        UUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    vendor_id = Column(
        UUID(as_uuid=True),
        ForeignKey("vendors.id", ondelete="SET NULL"),
        nullable=True
    )
    
    # AI-suggested values
    suggested_qty = Column(Integer, nullable=False)
    coverage_days = Column(Integer, default=30, nullable=False)
    
    # AI reasoning (complete breakdown)
    ai_reasoning = Column(
        JSON,
        nullable=False,
        comment="Complete AI reasoning: {base_sales, trend_factor, seasonal_factor, safety_stock, etc}"
    )
    
    # User edits
    user_edited_qty = Column(
        Integer,
        nullable=True,
        comment="User's manual override of suggested quantity"
    )
    lead_time_days = Column(
        Integer,
        nullable=True,
        comment="Vendor lead time (user can set)"
    )
    moq = Column(
        Integer,
        nullable=True,
        comment="Minimum Order Quantity (user can set)"
    )
    user_notes = Column(
        Text,
        nullable=True,
        comment="User's notes about this draft"
    )
    
    # Status
    status = Column(
        String(50),
        default="draft",
        nullable=False,
        index=True,
        comment="draft | completed | discarded"
    )
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )
    
    # Relationships
    store = relationship("Store", back_populates="drafts")
    product = relationship("Product", back_populates="drafts")
    vendor = relationship("Vendor", back_populates="drafts")
    
    def __repr__(self):
        return f"<Draft(id={self.id}, product_id={self.product_id}, suggested_qty={self.suggested_qty}, status={self.status})>"