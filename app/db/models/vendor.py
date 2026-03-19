"""
app/db/models/vendor.py
Vendor database model.
Represents a supplier/vendor with learned delivery info and contact details.
"""

from sqlalchemy import Column, String, Integer, Date, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class Vendor(Base):
    """
    Vendor/supplier model.
    Stores both operational data (lead time, coverage, MOQ) and contact information.
    """
    __tablename__ = "vendors"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign keys
    store_id = Column(
        UUID(as_uuid=True),
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # Vendor basic info
    name = Column(String(255), nullable=False)
    
    # ===== Operational data =====
    lead_time_days = Column(
        Integer,
        nullable=True,
        comment="Days from order to delivery (learned from drafts)"
    )
    default_coverage_days = Column(
        Integer,
        default=30,
        server_default="30",
        nullable=False,
        comment="Default coverage days for reorder drafts (user-configurable)"
    )
    moq = Column(
        Integer,
        nullable=True,
        comment="Minimum order quantity"
    )
    
    # ===== Contact information =====
    email = Column(String(255), nullable=True, comment="Vendor email for PO")
    phone = Column(String(50), nullable=True)
    contact_person = Column(String(255), nullable=True, comment="Contact person name")
    
    # Address
    address_line1 = Column(String(255), nullable=True)
    address_line2 = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)
    country = Column(String(100), nullable=True)
    
    # Additional info
    notes = Column(Text, nullable=True, comment="Internal notes about vendor")
    
    # ===== Tracking =====
    last_order_date = Column(Date, nullable=True)
    learned_from_drafts = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if lead_time was learned from user input"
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
    store = relationship("Store", back_populates="vendors")
    products = relationship("Product", back_populates="vendor")
    vendor_drafts = relationship("VendorDraft", back_populates="vendor", cascade="all, delete-orphan")
    purchase_orders = relationship("PurchaseOrder", back_populates="vendor")
    
    def __repr__(self):
        return f"<Vendor(id={self.id}, name={self.name}, lead_time={self.lead_time_days}, coverage={self.default_coverage_days})>"
    
    @property
    def has_contact_info(self) -> bool:
        """Check if vendor has contact information saved."""
        return bool(self.email or self.phone)
    
    @property
    def full_address(self) -> str:
        """Get formatted full address."""
        parts = [
            self.address_line1,
            self.address_line2,
            f"{self.city}, {self.state} {self.postal_code}" if self.city else None,
            self.country
        ]
        return "\n".join(filter(None, parts)) if any(parts) else ""