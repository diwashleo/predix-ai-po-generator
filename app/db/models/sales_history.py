"""
Sales History database model.
Stores daily sales data for trend analysis.
One record per product per day.
"""

from sqlalchemy import (
    Column, String, Integer, Date, Boolean,
    ForeignKey, DateTime, UniqueConstraint
)
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from uuid import uuid4

from app.db.session import Base


class SalesHistory(Base):
    __tablename__ = "sales_history"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))

    # Foreign keys — now match existing tables
    store_id = Column(
        String,
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    product_id = Column(
        String,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    date = Column(Date, nullable=False)
    quantity_sold = Column(Integer, default=0, nullable=False)
    is_promotional = Column(Boolean, default=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Relationship
    product = relationship("Product", back_populates="sales_history")

    # Ensure only one record per product per day
    __table_args__ = (
        UniqueConstraint("product_id", "date", name="uq_product_date"),
        {"comment": "One sales record per product per day"},
    )