"""
app/db/models/vendor_draft_items.py
Vendor Draft Item database model.
Represents one product in a vendor draft.
"""

from sqlalchemy import Column, Integer, String, Boolean, Numeric, DateTime, JSON, ForeignKey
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
    
    # ===== Quantities =====
    suggested_qty = Column(
        Integer, nullable=False,
        comment="AI-suggested quantity (original, never overwritten)"
    )
    user_edited_qty = Column(
        Integer, nullable=True,
        comment="User's manual override quantity (null = using AI suggestion)"
    )
    is_user_edited = Column(
        Boolean, default=False, server_default="false", nullable=False,
        comment="True if user manually changed the quantity"
    )
    current_stock = Column(
        Integer, nullable=False,
        comment="Stock at time of draft creation"
    )
    
    # ===== Coverage =====
    coverage_days = Column(
        Integer, default=30, server_default="30", nullable=False,
        comment="Days of sales this order should cover (default from vendor)"
    )
    
    # ===== Risk info (cached at creation) =====
    risk_level = Column(String(20), nullable=False, comment="High | Medium | Safe")
    days_left = Column(Numeric(10, 2), nullable=True)
    daily_sales = Column(Numeric(10, 2), nullable=True)
    
    # ===== AI reasoning (full breakdown) =====
    ai_reasoning = Column(
        JSON,
        nullable=False,
        default=dict,
        comment="Complete AI reasoning for this product's quantity"
    )
    
    # ===== Vendor constraints (cached) =====
    moq = Column(Integer, nullable=True, comment="Product's MOQ at creation time")
    
    # ===== Pricing =====
    unit_price = Column(Numeric(10, 2), nullable=True, comment="Price per unit if known")
    total_price = Column(Numeric(10, 2), nullable=True, comment="Quantity * unit_price")
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    vendor_draft = relationship("VendorDraft", back_populates="items")
    product = relationship("Product")
    
    @property
    def final_qty(self) -> int:
        """
        The actual quantity to use.
        Returns user_edited_qty if user overrode, otherwise suggested_qty.
        """
        if self.is_user_edited and self.user_edited_qty is not None:
            return self.user_edited_qty
        return self.suggested_qty
    
    def __repr__(self):
        edited = f", user_qty={self.user_edited_qty}" if self.is_user_edited else ""
        return f"<VendorDraftItem(product_id={self.product_id}, suggested={self.suggested_qty}{edited}, coverage={self.coverage_days}d)>"