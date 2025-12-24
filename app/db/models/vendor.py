"""
Vendor database model.
Represents a supplier/vendor with learned delivery info.
"""

from sqlalchemy import Column, String, Integer, Date, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class Vendor(Base):
    """
    Vendor/supplier model.
    Learns lead time and MOQ from user's draft edits.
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
    
    # Vendor info
    name = Column(String(255), nullable=False)
    
    # Learned information (from drafts)
    lead_time_days = Column(
        Integer,
        nullable=True,
        comment="Days from order to delivery (learned from drafts)"
    )
    moq = Column(
        Integer,
        nullable=True,
        comment="Minimum Order Quantity (learned from drafts)"
    )
    
    # Tracking
    last_order_date = Column(Date, nullable=True)
    learned_from_drafts = Column(
        Boolean,
        default=False,
        nullable=False,
        comment="True if lead_time/moq was learned from user input"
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
    drafts = relationship("Draft", back_populates="vendor")
    
    def __repr__(self):
        return f"<Vendor(id={self.id}, name={self.name}, lead_time={self.lead_time_days})>"