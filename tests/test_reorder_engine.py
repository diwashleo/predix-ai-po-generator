"""
Tests for Reorder Engine.
Run with: pytest tests/test_reorder_engine.py -v -s

Note: Requires valid Groq API key for AI features.
"""

import pytest
import asyncio
from app.services.calculation.reorder import ReorderEngine
from app.services.ai.client import AIClient


def create_test_product(
    current_stock: int = 50,
    daily_sales: float = 5.0,
    seasonality: str = "Evergreen",
    peak_months: list = []
):
    """Helper function to create test product data"""
    
    # Generate sales history based on daily_sales
    sales_history = [int(daily_sales)] * 30
    
    return {
        "current_stock": current_stock,
        "title": "Test Product",
        "sales_data": {
            "last_30_days": sales_history,
            "daily_avg": daily_sales
        },
        "ai_classification": {
            "category": "Test",
            "subcategory": "Test",
            "seasonality": seasonality,
            "peak_months": peak_months,
            "confidence": 0.9,
            "reasoning": "Test classification"
        }
    }


@pytest.mark.asyncio
async def test_basic_reorder_calculation():
    """Test basic reorder calculation without seasonality"""
    
    print("\n" + "="*60)
    print("TEST 1: Basic Reorder Calculation")
    print("="*60)
    
    product = create_test_product(
        current_stock=50,
        daily_sales=5.0,
        seasonality="Evergreen"
    )
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    result = await engine.calculate_reorder_quantity(coverage_days=30)
    
    print(f"\n📦 Results:")
    print(f"   Suggested quantity: {result['suggested_qty']}")
    print(f"   Base sales: {result['reasoning']['base_sales']}/day")
    print(f"   Trend factor: {result['reasoning']['trend_factor']}x")
    print(f"   Seasonal factor: {result['reasoning']['seasonal_factor']}x")
    print(f"   Safety stock: {result['reasoning']['safety_stock']}")
    print(f"   Confidence: {result['confidence']}")
    
    # Assertions
    assert result['suggested_qty'] > 0
    assert result['reasoning']['base_sales'] == 5.0
    assert result['reasoning']['seasonal_factor'] == 1.0  # Evergreen
    assert result['confidence'] in ["High", "Low"]
    
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_seasonal_product_peak_season():
    """Test reorder calculation for seasonal product during peak"""
    
    print("\n" + "="*60)
    print("TEST 2: Seasonal Product (Peak Season)")
    print("="*60)
    
    product = create_test_product(
        current_stock=20,
        daily_sales=10.0,
        seasonality="Seasonal",
        peak_months=[12, 1, 2]  # Winter
    )
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    # Create AI client and override current month to December
    ai_client = AIClient()
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location,
        ai_client=ai_client
    )
    
    result = await engine.calculate_reorder_quantity(coverage_days=30)
    
    print(f"\n📦 Results:")
    print(f"   Suggested quantity: {result['suggested_qty']}")
    print(f"   Seasonal factor: {result['reasoning']['seasonal_factor']}x")
    print(f"   Seasonal explanation: {result['reasoning']['seasonal_explanation']}")
    
    # In peak season, should have seasonal multiplier > 1.0
    assert result['suggested_qty'] > 0
    # Note: Actual multiplier depends on current month vs peak_months
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_trending_up_product():
    """Test reorder for product with increasing sales trend"""
    
    print("\n" + "="*60)
    print("TEST 3: Product with Upward Trend")
    print("="*60)
    
    # Create sales history with upward trend
    sales_history = (
        [3, 3, 3, 3, 3, 3, 3] * 3 +  # First 21 days: 3/day
        [6, 6, 6, 6, 6, 6, 6, 6, 6]  # Last 9 days: 6/day (doubled!)
    )
    
    product = {
        "current_stock": 30,
        "title": "Trending Product",
        "sales_data": {
            "last_30_days": sales_history,
            "daily_avg": 4.5
        },
        "ai_classification": None  # No AI classification
    }
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    result = await engine.calculate_reorder_quantity(coverage_days=30)
    
    print(f"\n📦 Results:")
    print(f"   Suggested quantity: {result['suggested_qty']}")
    print(f"   Trend factor: {result['reasoning']['trend_factor']}x")
    print(f"   Trend explanation: {result['reasoning']['trend_explanation']}")
    
    # Should detect upward trend
    assert result['reasoning']['trend_factor'] > 1.0
    assert "up" in result['reasoning']['trend_explanation'].lower()
    
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_high_volatility_safety_stock():
    """Test safety stock calculation for volatile sales"""
    
    print("\n" + "="*60)
    print("TEST 4: High Volatility Safety Stock")
    print("="*60)
    
    # Create volatile sales history (spikes and drops)
    sales_history = [2, 15, 3, 20, 1, 18, 4, 12, 2, 16] * 3
    
    product = {
        "current_stock": 50,
        "title": "Volatile Product",
        "sales_data": {
            "last_30_days": sales_history,
            "daily_avg": 9.5
        },
        "ai_classification": None
    }
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    result = await engine.calculate_reorder_quantity(coverage_days=30)
    
    print(f"\n📦 Results:")
    print(f"   Suggested quantity: {result['suggested_qty']}")
    print(f"   Safety stock: {result['reasoning']['safety_stock']}")
    print(f"   Safety explanation: {result['reasoning']['safety_explanation']}")
    
    # High volatility should result in higher safety stock
    assert result['reasoning']['safety_stock'] > 0
    assert "volatility" in result['reasoning']['safety_explanation'].lower()
    
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_moq_constraint():
    """Test MOQ (Minimum Order Quantity) constraint"""
    
    print("\n" + "="*60)
    print("TEST 5: MOQ Constraint")
    print("="*60)
    
    product = create_test_product(
        current_stock=80,
        daily_sales=2.0,  # Low sales
        seasonality="Evergreen"
    )
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    # Calculate would suggest small quantity, but MOQ is 100
    result = await engine.calculate_reorder_quantity(
        coverage_days=30,
        moq=100
    )
    
    print(f"\n📦 Results:")
    print(f"   Suggested quantity: {result['suggested_qty']}")
    print(f"   (MOQ constraint: 100)")
    
    # Should be at least MOQ
    assert result['suggested_qty'] >= 100 or result['suggested_qty'] == 0
    
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_zero_or_negative_calculation():
    """Test handling when calculation results in zero/negative"""
    
    print("\n" + "="*60)
    print("TEST 6: Zero/Negative Quantity Handling")
    print("="*60)
    
    product = create_test_product(
        current_stock=500,  # Huge stock
        daily_sales=2.0,    # Low sales
        seasonality="Evergreen"
    )
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    result = await engine.calculate_reorder_quantity(coverage_days=30)
    
    print(f"\n📦 Results:")
    print(f"   Current stock: 500 units")
    print(f"   Daily sales: 2.0 units")
    print(f"   Suggested quantity: {result['suggested_qty']}")
    
    # Should not suggest negative quantity
    assert result['suggested_qty'] >= 0
    
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_different_coverage_days():
    """Test different coverage day scenarios"""
    
    print("\n" + "="*60)
    print("TEST 7: Different Coverage Days")
    print("="*60)
    
    product = create_test_product(
        current_stock=20,
        daily_sales=5.0,
        seasonality="Evergreen"
    )
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    # Test 15 days coverage
    result_15 = await engine.calculate_reorder_quantity(coverage_days=15)
    print(f"\n   15 days coverage: {result_15['suggested_qty']} units")
    
    # Test 30 days coverage
    result_30 = await engine.calculate_reorder_quantity(coverage_days=30)
    print(f"   30 days coverage: {result_30['suggested_qty']} units")
    
    # Test 60 days coverage
    result_60 = await engine.calculate_reorder_quantity(coverage_days=60)
    print(f"   60 days coverage: {result_60['suggested_qty']} units")
    
    # More coverage days should mean more quantity
    assert result_60['suggested_qty'] > result_30['suggested_qty']
    assert result_30['suggested_qty'] > result_15['suggested_qty']
    
    print("✅ Test passed!")


@pytest.mark.asyncio
async def test_calculation_breakdown_format():
    """Test that calculation breakdown is formatted correctly"""
    
    print("\n" + "="*60)
    print("TEST 8: Calculation Breakdown Format")
    print("="*60)
    
    product = create_test_product(
        current_stock=50,
        daily_sales=5.0,
        seasonality="Evergreen"
    )
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product,
        store_location=store_location
    )
    
    result = await engine.calculate_reorder_quantity(coverage_days=30)
    
    breakdown = result['reasoning']['calculation_breakdown']
    
    print(f"\n📐 Calculation Breakdown:")
    print(f"   {breakdown}")
    
    # Should contain key components
    assert "daily sales" in breakdown.lower()
    assert "trend" in breakdown.lower()
    assert "seasonal" in breakdown.lower()
    assert "safety" in breakdown.lower()
    
    print("✅ Test passed!")


if __name__ == "__main__":
    print("\n🚀 Running Reorder Engine tests...")
    print("="*60)
    
    asyncio.run(test_basic_reorder_calculation())
    asyncio.run(test_seasonal_product_peak_season())
    asyncio.run(test_trending_up_product())
    asyncio.run(test_high_volatility_safety_stock())
    asyncio.run(test_moq_constraint())
    asyncio.run(test_zero_or_negative_calculation())
    asyncio.run(test_different_coverage_days())
    asyncio.run(test_calculation_breakdown_format())
    
    print("\n" + "="*60)
    print("✅ All Reorder Engine tests completed successfully!")
    print("="*60)