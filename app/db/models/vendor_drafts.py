"""
app/db/models/vendor_drafts.py
Vendor Draft database model.
Represents an auto-generated PO draft for one vendor.
Contains multiple products from that vendor.

FIXED: Removed circular foreign key to purchase_orders.
"""

from sqlalchemy import Column, String, Integer, Numeric, DateTime, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime, timedelta
import uuid
from app.db.session import Base


class VendorDraft(Base):
    """
    Vendor-level draft model.
    One draft per vendor, contains multiple products.
    Auto-created after sync if vendor has high-risk products.
    """
    __tablename__ = "vendor_drafts"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign keys
    store_id = Column(
        UUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    vendor_id = Column(
        UUID(as_uuid=True),
        ForeignKey("vendors.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # Draft summary
    total_products = Column(Integer, nullable=False, comment="Number of products in this draft")
    total_quantity = Column(Integer, nullable=False, comment="Total units across all products")
    estimated_cost = Column(Numeric(10, 2), nullable=True, comment="Estimated total cost if prices available")
    
    # Vendor info (cached for convenience)
    vendor_lead_time_days = Column(Integer, nullable=True, comment="Cached from vendor at creation time")
    
    # Status
    status = Column(
        String(50),
        default="draft",
        nullable=False,
        index=True,
        comment="draft | converted | expired"
    )
    
    # Lifecycle
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(
        DateTime,
        default=lambda: datetime.utcnow() + timedelta(days=7),
        nullable=False,
        comment="Auto-delete after 7 days if not converted"
    )
    
    # FIXED: Store PO ID as string without foreign key constraint
    # This breaks the circular dependency
    converted_to_po_id = Column(
        String(36),  # Changed from UUID with FK to plain String
        nullable=True,
        comment="Reference to PO UUID if converted (stored as string to avoid circular FK)"
    )
    converted_at = Column(DateTime, nullable=True)
    
    # Relationships
    store = relationship("Store", back_populates="vendor_drafts")
    vendor = relationship("Vendor", back_populates="vendor_drafts")
    items = relationship("VendorDraftItem", back_populates="vendor_draft", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<VendorDraft(id={self.id}, vendor_id={self.vendor_id}, total_products={self.total_products}, status={self.status})>"