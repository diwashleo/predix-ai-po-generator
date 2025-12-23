from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from uuid import uuid4

from app.db.session import Base


class Draft(Base):
    __tablename__ = "drafts"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    product_id = Column(String, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)

    coverage_days = Column(Integer, nullable=False)  # 7–90
    suggested_qty = Column(Integer, nullable=False)

    # User overrides
    user_edited_qty = Column(Integer, nullable=True)
    lead_time_days = Column(Integer, nullable=True)
    moq = Column(Integer, nullable=True)
    user_notes = Column(Text, nullable=True)

    # AI reasoning stored as JSON to preserve full structure
    ai_reasoning = Column(JSON, nullable=False)

    status = Column(String, default="draft")  # "draft", "completed", "discarded"

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationship
    product = relationship("Product", back_populates="drafts")