"""
app/db/models/product.py
Product database model.
Stores product data from Shopify with AI classification and risk analysis.
"""

from sqlalchemy import Column, String, Integer, Numeric, Boolean, DateTime, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.db.session import Base


class Product(Base):
    """
    Product model with inventory risk analysis.
    """
    __tablename__ = "products"
    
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
        ForeignKey("vendors.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Vendor/supplier for this product"
    )
    
    # Shopify identifiers
    shopify_product_id = Column(String(100), nullable=False)
    shopify_variant_id = Column(String(100), nullable=True)
    
    # Basic product info
    sku = Column(String(255), nullable=True, index=True)
    title = Column(String, nullable=False)
    
    # Inventory
    current_stock = Column(Integer, default=0, nullable=False)

    # Minimum Order Quantity (learned from drafts) - PRODUCT LEVEL
    moq = Column(
        Integer,
        nullable=True,
        comment="Minimum Order Quantity for this specific product (learned from user)"
    )
    
    # Pricing
    unit_cost = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Cost per unit (if available)"
    )

    # SP
    selling_price = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Selling price to customer (retail price)"
    )
    
    # Currency
    currency = Column(
        String(3),
        default="USD",
        nullable=False,
        comment="Currency code (USD, EUR, GBP, etc.)"
    )

    
    # Sales analytics (cached from sales_history calculations)
    daily_avg = Column(
        Numeric(10, 2),
        nullable=True,
        comment="Cached daily average sales"
    )
    
    trend_factor = Column(
        Numeric(5, 2),
        default=1.0,
        nullable=True,
        comment="Sales trend factor (0.8-1.3)"
    )
    
    volatility = Column(
        Numeric(5, 2),
        nullable=True,
        comment="Sales volatility coefficient"
    )
    
    seasonal_factor = Column(
        Numeric(5, 2),
        default=1.0,
        nullable=True,
        comment="Current seasonal multiplier (1.0-2.5x)"
    )
    
    # Sales data (full 30-day history)
    sales_data = Column(
        JSON,
        nullable=True,
        comment="Sales analytics: {last_30_days: [], daily_avg, last_7_avg, volatility}"
    )
    
    # AI classification (cached from AI service)
    ai_classification = Column(
        JSON,
        nullable=True,
        comment="AI classification: {category, seasonality, peak_months, confidence, reasoning}"
    )
    
    # Risk analysis (calculated by RiskCalculator)
    days_left = Column(Numeric(10, 2), nullable=True)
    risk_level = Column(
        String(20),
        nullable=True,
        index=True,
        comment="High | Medium | Safe"
    )
    low_confidence = Column(Boolean, default=False, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )
    last_calculated_at = Column(
        DateTime,
        nullable=True,
        comment="Last time risk was calculated"
    )
    
    # Relationships
    store = relationship("Store", back_populates="products")
    vendor = relationship("Vendor", back_populates="products")
    sales_history = relationship(
        "SalesHistory",
        back_populates="product",
        cascade="all, delete-orphan"
    )
    
    def __repr__(self):
        return f"<Product(id={self.id}, sku={self.sku}, title={self.title}, risk={self.risk_level})>"

    # CALCULATED PROPERTIES:
    @property
    def profit_margin(self) -> float | None:
        """
        Calculate profit margin percentage.
        
        Formula: ((selling_price - unit_cost) / selling_price) * 100
        
        Returns:
            Profit margin percentage (0-100) or None if prices not available
        """
        if self.unit_cost and self.selling_price and self.selling_price > 0:
            cost = float(self.unit_cost)
            price = float(self.selling_price)
            return ((price - cost) / price) * 100
        return None

    @property
    def profit_per_unit(self) -> float | None:
        """
        Calculate profit per unit sold.
        
        Formula: selling_price - unit_cost
        
        Returns:
            Profit per unit in currency or None
        """
        if self.unit_cost and self.selling_price:
            return float(self.selling_price) - float(self.unit_cost)
        return None

    @property
    def inventory_value_cost(self) -> float | None:
        """
        Calculate total inventory value at cost price.
        
        Formula: current_stock * unit_cost
        
        Returns:
            Total value at cost or None
        """
        if self.unit_cost:
            return self.current_stock * float(self.unit_cost)
        return None

    @property
    def inventory_value_retail(self) -> float | None:
        """
        Calculate total inventory value at retail price.
        
        Formula: current_stock * selling_price
        
        Returns:
            Total value at retail or None
        """
        if self.selling_price:
            return self.current_stock * float(self.selling_price)
        return None

    @property
    def potential_profit(self) -> float | None:
        """
        Calculate potential profit if all inventory sells.
        
        Formula: current_stock * (selling_price - unit_cost)
        
        Returns:
            Potential profit or None
        """
        if self.profit_per_unit:
            return self.current_stock * self.profit_per_unit
        return None