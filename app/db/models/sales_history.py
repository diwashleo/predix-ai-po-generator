"""
Sales History database model.
Stores daily sales data for trend analysis.
"""

from sqlalchemy import Column, Integer, Date, Boolean, DateTime, ForeignKey, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class SalesHistory(Base):
    """
    Daily sales history model.
    One record per product per day.
    Used by RiskCalculator for trend analysis.
    """
    __tablename__ = "sales_history"
    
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
    
    # Sales data
    date = Column(Date, nullable=False, index=True)
    quantity_sold = Column(Integer, default=0, nullable=False)
    
    # Flags
    is_promotional = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if this was a spike day (promotion/sale)"
    )
    
    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    product = relationship("Product", back_populates="sales_history")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('product_id', 'date', name='uix_product_date'),
        Index('ix_sales_history_date', 'date'),
        {'comment': 'Daily sales history for products'}
    )
    
    def __repr__(self):
        return f"<SalesHistory(product_id={self.product_id}, date={self.date}, qty={self.quantity_sold})>"