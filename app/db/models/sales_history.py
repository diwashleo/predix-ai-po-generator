"""
app/db/models/sales_history.py
Sales History database model.
Stores daily sales data for trend analysis.
"""

from sqlalchemy import Column, Integer, Date, Boolean, Numeric, DateTime, ForeignKey, UniqueConstraint, Index, String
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

    selling_price = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Selling price per unit at time of sale"
    )
    
    unit_cost = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Cost per unit at time of sale"
    )
    
    total_revenue = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Total revenue: quantity_sold * selling_price"
    )
    
    total_cost = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Total cost: quantity_sold * unit_cost"
    )
    
    currency = Column(
        String(3),
        default="USD",
        nullable=False,
        comment="Currency code"
    )
    
    shopify_order_id = Column(
        String(100),
        nullable=True,
        index=True,
        comment="Reference to Shopify order ID"
    )
    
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
        UniqueConstraint('product_id', 'date', 'shopify_order_id', name='uix_product_date_order'),
        Index('ix_sales_history_date', 'date'),
        {'comment': 'Daily sales history for products'}
    )
    
    def __repr__(self):
        return f"<SalesHistory(product_id={self.product_id}, date={self.date}, qty={self.quantity_sold})>"
    
    # CALCULATED PROPERTIES: 
    @property
    def profit(self) -> float | None:
        """
        Calculate profit for this sale.
        
        Formula: total_revenue - total_cost
        
        Returns:
            Profit amount or None
        """
        if self.total_revenue is not None and self.total_cost is not None:
            return float(self.total_revenue) - float(self.total_cost)
        return None
    
    @property
    def profit_margin(self) -> float | None:
        """
        Calculate profit margin percentage for this sale.
        
        Formula: (profit / total_revenue) * 100
        
        Returns:
            Profit margin percentage or None
        """
        if self.total_revenue and float(self.total_revenue) > 0 and self.profit is not None:
            return (self.profit / float(self.total_revenue)) * 100
        return None