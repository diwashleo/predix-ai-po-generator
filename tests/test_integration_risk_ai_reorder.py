"""
Integration test: Risk Calculator + AI + Reorder Engine working together.
This tests the full flow from raw data to smart reorder suggestion.
"""

import pytest
import asyncio
from app.services.calculation.risk import RiskCalculator
from app.services.ai.client import AIClient
from app.services.calculation.reorder import ReorderEngine


@pytest.mark.asyncio
async def test_full_flow_winter_jacket():
    """
    Full integration test: Winter jacket in December (peak season).
    Tests the entire flow from sales data to final quantity.
    """
    
    print("\n" + "="*70)
    print("INTEGRATION TEST: Winter Jacket - Full Flow")
    print("="*70)
    
    # Step 1: Start with raw product data
    print("\n📦 Step 1: Raw Product Data")
    
    sales_history = [
        # First 23 days: ~3 per day
        3, 2, 4, 3, 2, 3, 4, 3, 2, 3, 4, 3, 2, 3, 4, 3, 2, 3, 4, 3, 2, 3, 4,
        # Last 7 days: ~6 per day (trending up!)
        6, 5, 7, 6, 5, 6, 7
    ]
    
    product_title = "Winter Parka - Heavy Duty Insulated Jacket"
    current_stock = 25
    
    print(f"   Product: {product_title}")
    print(f"   Current stock: {current_stock} units")
    print(f"   Sales last 30 days: {sum(sales_history)} total")
    
    # Step 2: Calculate risk (using RiskCalculator)
    print("\n📊 Step 2: Risk Analysis")
    
    risk_calc = RiskCalculator(
        current_stock=current_stock,
        sales_history=sales_history
    )
    risk_result = risk_calc.get_complete_analysis()
    
    print(f"   Daily average: {risk_result['daily_avg']:.2f}")
    print(f"   Days left: {risk_result['days_left']:.1f}")
    print(f"   Risk level: {risk_result['risk_level']}")
    print(f"   Trend: {risk_result['trend_factor']:.2f}x")
    print(f"   Volatility: {risk_result['volatility']:.2f}")
    
    # Step 3: Classify with AI
    print("\n🤖 Step 3: AI Product Classification")
    
    ai_client = AIClient()
    classification = await ai_client.classify_product(
        title=product_title,
        description="Heavy-duty waterproof winter jacket for extreme cold",
        tags=["winter", "outerwear", "jacket"]
    )
    
    print(f"   Category: {classification['category']}")
    print(f"   Seasonality: {classification['seasonality']}")
    print(f"   Peak months: {classification['peak_months']}")
    print(f"   Confidence: {classification['confidence']:.2f}")
    
    # Step 4: Calculate smart reorder quantity
    print("\n🧮 Step 4: Smart Reorder Calculation")
    
    product_data = {
        "current_stock": current_stock,
        "title": product_title,
        "sales_data": {
            "last_30_days": sales_history,
            "daily_avg": risk_result['daily_avg']
        },
        "ai_classification": classification
    }
    
    store_location = {
        "hemisphere": "Northern",
        "country": "US"
    }
    
    engine = ReorderEngine(
        product_data=product_data,
        store_location=store_location,
        ai_client=ai_client
    )
    
    result = await engine.calculate_reorder_quantity(
        coverage_days=30,
        lead_time_days=14,
        moq=50
    )
    
    print(f"\n   Suggested quantity: {result['suggested_qty']} units")
    print(f"   Confidence: {result['confidence']}")
    
    # Step 5: Show reasoning breakdown
    print("\n💡 Step 5: Reasoning Breakdown")
    reasoning = result['reasoning']
    
    print(f"   Base sales: {reasoning['base_sales']}/day")
    print(f"   Trend factor: {reasoning['trend_factor']}x")
    print(f"     → {reasoning['trend_explanation']}")
    print(f"   Seasonal factor: {reasoning['seasonal_factor']}x")
    print(f"     → {reasoning['seasonal_explanation']}")
    print(f"   Safety stock: {reasoning['safety_stock']} units")
    print(f"     → {reasoning['safety_explanation']}")
    print(f"   Coverage: {reasoning['coverage_days']} days")
    print(f"\n   Formula: {reasoning['calculation_breakdown']}")
    
    # Assertions
    assert result['suggested_qty'] > 0
    assert classification['seasonality'] == 'Seasonal'
    assert risk_result['risk_level'] in ['High', 'Medium', 'Safe']
    
    print("\n" + "="*70)
    print("✅ Integration test completed successfully!")
    print("="*70)


if __name__ == "__main__":
    asyncio.run(test_full_flow_winter_jacket())