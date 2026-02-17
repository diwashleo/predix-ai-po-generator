"""
app/db/models/store.py
Store database model.
Represents a Shopify store connected to Predix.
"""

from sqlalchemy import Column, String, DateTime, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class Store(Base):
    """
    Shopify store model.
    One store can have many products, vendors, and drafts.
    Connected via OAuth, stores access token and sync status.
    """
    __tablename__ = "stores"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Owner
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)

    # Shopify connection
    shopify_store_url = Column(String(255), unique=True, nullable=False, index=True)
    shopify_access_token = Column(String, nullable=False)  # Encrypted
    
    # Store information
    store_location = Column(
        JSON,
        nullable=True,
        comment="Store location: {hemisphere, country, timezone, city}"
    )
    
    # Subscription
    subscription_status = Column(
        String(50),
        default="trial",
        nullable=False,
        index=True,
        comment="trial | active | expired | cancelled"
    )
    trial_ends_at = Column(DateTime, nullable=True)

    shopify_subscription_id = Column(String, nullable=True)
    
    # Settings
    settings = Column(
        JSON,
        default=dict,
        comment="User preferences: {default_coverage_days, risk_thresholds, etc}"
    )
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    last_sync_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="stores")
    products = relationship("Product", back_populates="store", cascade="all, delete-orphan")
    vendors = relationship("Vendor", back_populates="store", cascade="all, delete-orphan")
    vendor_drafts = relationship("VendorDraft", back_populates="store", cascade="all, delete-orphan")
    purchase_orders = relationship("PurchaseOrder", back_populates="store", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Store(id={self.id}, url={self.shopify_store_url}, status={self.subscription_status})>"