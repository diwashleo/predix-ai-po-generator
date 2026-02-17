"""
app/db/models/purchase_order_items.py
Purchase Order Item database model.
Represents one product line in a purchase order.
"""

from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class PurchaseOrderItem(Base):
    """
    Individual product line in a purchase order.
    """
    __tablename__ = "purchase_order_items"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign keys
    purchase_order_id = Column(
        UUID(as_uuid=True),
        ForeignKey("purchase_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
        comment="Can be null if product deleted"
    )
    
    # Product info (cached at PO creation)
    product_title = Column(String, nullable=False)
    product_sku = Column(String(255), nullable=True)
    
    # Quantity
    quantity = Column(Integer, nullable=False)
    
    # Pricing
    unit_price = Column(Numeric(10, 2), nullable=True)
    total_price = Column(Numeric(10, 2), nullable=True, comment="quantity * unit_price")
    
    # Stock tracking (for auto-receive detection)
    stock_before = Column(Integer, nullable=True, comment="Stock level when PO was created")
    stock_after = Column(Integer, nullable=True, comment="Stock level when marked received")
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    purchase_order = relationship("PurchaseOrder", back_populates="items")
    product = relationship("Product")
    
    def __repr__(self):
        return f"<PurchaseOrderItem(id={self.id}, product_title={self.product_title}, quantity={self.quantity})>"