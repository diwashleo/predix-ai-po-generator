"""
app/db/models/purchase_orders.py
Purchase Order database model.
Created from vendor drafts when user clicks "Create PO".
"""

from sqlalchemy import Column, String, Integer, Numeric, DateTime, Text, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class PurchaseOrder(Base):
    """
    Purchase Order model.
    Created when user converts a vendor draft to PO.
    """
    __tablename__ = "purchase_orders"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # PO Number (human-readable)
    po_number = Column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        comment="PO-2024-001 format"
    )
    
    # Foreign keys
    store_id = Column(
        UUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    vendor_id = Column(
        UUID(as_uuid=True),
        ForeignKey("vendors.id", ondelete="SET NULL"),
        nullable=True
    )
    vendor_draft_id = Column(
        UUID(as_uuid=True),
        ForeignKey("vendor_drafts.id", ondelete="SET NULL"),
        nullable=True,
        comment="Original vendor draft that created this PO"
    )
    
    # PO summary
    total_items = Column(Integer, nullable=False)
    total_quantity = Column(Integer, nullable=False)
    total_cost = Column(Numeric(10, 2), nullable=True)
    
    # Vendor info (cached)
    vendor_name = Column(String(255), nullable=False)
    vendor_lead_time_days = Column(Integer, nullable=True)
    expected_delivery_date = Column(DateTime, nullable=True, comment="created_at + lead_time")
    
    # User notes
    notes = Column(Text, nullable=True, comment="User notes added to PO")
    
    # Status tracking
    status = Column(
        String(50),
        default="created",
        nullable=False,
        index=True,
        comment="created | shared"
    )
    
    # ============================================================
    # SHAREABLE LINK FIELDS
    # ============================================================
    share_token = Column(
        String(64),
        unique=True,
        nullable=True,
        index=True,
        comment="Random token for public share link"
    )
    shared_at = Column(
        DateTime,
        nullable=True,
        comment="When the share link was first generated"
    )
    share_expires_at = Column(
        DateTime,
        nullable=True,
        comment="Share link expiry (30 days after shared_at)"
    )
    
    # Lifecycle timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    sent_at = Column(DateTime, nullable=True, comment="When PO was sent to vendor")
    received_at = Column(DateTime, nullable=True, comment="When order was received (auto or manual)")
    auto_received = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if auto-detected by stock increase"
    )
    
    # Relationships
    store = relationship("Store", back_populates="purchase_orders")
    vendor = relationship("Vendor", back_populates="purchase_orders")
    items = relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<PurchaseOrder(po_number={self.po_number}, vendor={self.vendor_name}, status={self.status})>"