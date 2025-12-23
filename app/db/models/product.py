from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from uuid import uuid4

from app.db.session import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    store_id = Column(String, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False, index=True)

    sku = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    vendor_id = Column(String, ForeignKey("vendors.id"), nullable=True, index=True)

    current_stock = Column(Integer, default=0, nullable=False)

    # Sales & AI-derived fields (computed and stored for performance)
    daily_avg = Column(Float, nullable=True)                    # Weighted average daily sales
    days_left = Column(Float, nullable=True)                    # Estimated days until stockout
    risk_level = Column(String, nullable=True)                   # "High", "Medium", "Safe"
    low_confidence = Column(Integer, default=0, nullable=False)  # Boolean as int (0/1)

    # Full analytics (stored as JSON for flexibility)
    sales_data = Column(JSON, nullable=True)  # Matches SalesData model
    ai_classification = Column(JSON, nullable=True)  # Matches AIClassification model

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_calculated_at = Column(DateTime(timezone=True), nullable=True)  # When risk was last updated

    # Relationships
    store = relationship("Store", back_populates="products")
    vendor = relationship("Vendor", back_populates="products")
    drafts = relationship("Draft", back_populates="product", cascade="all, delete-orphan")
    sales_history = relationship("SalesHistory", back_populates="product", cascade="all, delete-orphan", order_by="desc(SalesHistory.date)")