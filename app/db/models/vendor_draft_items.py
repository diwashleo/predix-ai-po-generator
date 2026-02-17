"""
app/db/models/vendor_draft_items.py
Vendor Draft Item database model.
Represents one product in a vendor draft.
"""

from sqlalchemy import Column, Integer, String, Numeric, DateTime, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class VendorDraftItem(Base):
    """
    Individual product item in a vendor draft.
    """
    __tablename__ = "vendor_draft_items"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign keys
    vendor_draft_id = Column(
        UUID(as_uuid=True),
        ForeignKey("vendor_drafts.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # Quantities
    suggested_qty = Column(Integer, nullable=False, comment="AI-suggested quantity")
    user_edited_qty = Column(Integer, nullable=True, comment="User override (if edited)")
    current_stock = Column(Integer, nullable=False, comment="Stock at time of creation")
    
    # Risk info (cached at creation)
    risk_level = Column(String(20), nullable=False, comment="High | Medium | Safe")
    days_left = Column(Numeric(10, 2), nullable=True)
    daily_sales = Column(Numeric(10, 2), nullable=True)
    
    # AI reasoning (full breakdown for this product)
    ai_reasoning = Column(
        JSON,
        nullable=False,
        default=dict,
        comment="Complete AI reasoning for this product's quantity"
    )
    
    # Product MOQ (cached)
    moq = Column(Integer, nullable=True, comment="Product's MOQ at creation time")
    
    # Pricing (if available)
    unit_price = Column(Numeric(10, 2), nullable=True, comment="Price per unit if known")
    total_price = Column(Numeric(10, 2), nullable=True, comment="Quantity * unit_price")
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    vendor_draft = relationship("VendorDraft", back_populates="items")
    product = relationship("Product")
    
    def __repr__(self):
        return f"<VendorDraftItem(id={self.id}, product_id={self.product_id}, suggested_qty={self.suggested_qty})>"