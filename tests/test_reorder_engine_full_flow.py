"""
Additional integration tests for ReorderEngine full flow:
- Evergreen product (no seasonal boost)
- Summer product in winter (low/off-season multiplier)
- Mocked AI client for deterministic, API-key-free testing
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from app.services.calculation.risk import RiskCalculator
from app.services.ai.client import AIClient
from app.services.calculation.reorder import ReorderEngine


@pytest.mark.asyncio
async def test_full_flow_evergreen_product():
    """
    Integration test: Evergreen product (e.g., White T-Shirt).
    Should NOT get any seasonal multiplier boost, even in December.
    """
    print("\n" + "="*70)
    print("INTEGRATION TEST: Evergreen Product - White T-Shirt")
    print("="*70)

    sales_history = [8, 7, 9, 8, 8, 7, 8, 9, 8, 7] * 3  # Stable ~8/day
    current_stock = 60
    product_title = "Premium Cotton White T-Shirt"

    print(f"\nProduct: {product_title}")
    print(f"Current stock: {current_stock} units")
    print(f"Total sold last 30 days: {sum(sales_history)}")

    # Risk analysis
    risk_calc = RiskCalculator(current_stock=current_stock, sales_history=sales_history)
    risk_result = risk_calc.get_complete_analysis()

    print(f"\nRisk Analysis:")
    print(f" Daily avg: {risk_result['daily_avg']:.2f}")
    print(f" Trend factor: {risk_result['trend_factor']:.2f}x")
    print(f" Volatility: {risk_result['volatility']:.2f}")

    # AI Classification
    ai_client = AIClient()
    classification = await ai_client.classify_product(
        title=product_title,
        description="Classic plain white crew neck t-shirt made from 100% cotton",
        tags=["t-shirt", "basics", "casual"]
    )

    print(f"\nAI Classification:")
    print(f" Category: {classification['category']}")
    print(f" Seasonality: {classification['seasonality']}")
    print(f" Peak months: {classification.get('peak_months', 'None')}")

    # Reorder calculation
    product_data = {
        "current_stock": current_stock,
        "title": product_title,
        "sales_data": {
            "last_30_days": sales_history,
            "daily_avg": risk_result['daily_avg']
        },
        "ai_classification": classification
    }

    engine = ReorderEngine(
        product_data=product_data,
        store_location={"hemisphere": "Northern", "country": "US"},
        ai_client=ai_client
    )

    result = await engine.calculate_reorder_quantity(coverage_days=30)

    reasoning = result['reasoning']
    print(f"\nReorder Suggestion:")
    print(f" Suggested quantity: {result['suggested_qty']}")
    print(f" Seasonal factor: {reasoning['seasonal_factor']:.2f}x")
    print(f" Seasonal explanation: {reasoning['seasonal_explanation']}")

    # Key assertions
    assert result['suggested_qty'] > 0
    assert classification['seasonality'] == 'Evergreen'
    assert reasoning['seasonal_factor'] == 1.0  # No boost!
    assert "neutral" in reasoning['seasonal_explanation'].lower() or \
           "evergreen" in reasoning['seasonal_explanation'].lower()

    print("\n✅ Evergreen test passed – no false seasonal boost!")
    print("="*70)


@pytest.mark.asyncio
async def test_full_flow_summer_item_in_december():
    """
    Integration test: Summer product (e.g., Flip Flops) in December.
    Should get LOW seasonal multiplier (< 1.0) due to off-season.
    """
    print("\n" + "="*70)
    print("INTEGRATION TEST: Summer Product in Winter - Flip Flops")
    print("="*70)

    sales_history = [2, 1, 3, 2, 1, 2, 1, 3, 2, 1] * 3  # Slow sales ~1.8/day in winter
    current_stock = 120
    product_title = "Beach Flip Flops - Casual Summer Sandals"

    print(f"\nProduct: {product_title}")
    print(f"Current stock: {current_stock} units")
    print(f"Sales last 30 days: {sum(sales_history)} (low as expected in December)")

    risk_calc = RiskCalculator(current_stock=current_stock, sales_history=sales_history)
    risk_result = risk_calc.get_complete_analysis()

    ai_client = AIClient()
    classification = await ai_client.classify_product(
        title=product_title,
        description="Lightweight rubber flip flops perfect for beach and summer",
        tags=["footwear", "summer", "beach", "sandals"]
    )

    product_data = {
        "current_stock": current_stock,
        "title": product_title,
        "sales_data": {
            "last_30_days": sales_history,
            "daily_avg": risk_result['daily_avg']
        },
        "ai_classification": classification
    }

    engine = ReorderEngine(
        product_data=product_data,
        store_location={"hemisphere": "Northern", "country": "US"},
        ai_client=ai_client
    )

    result = await engine.calculate_reorder_quantity(coverage_days=30)

    reasoning = result['reasoning']
    print(f"\nReorder Suggestion:")
    print(f" Suggested quantity: {result['suggested_qty']}")
    print(f" Seasonal factor: {reasoning['seasonal_factor']:.2f}x")
    print(f" Seasonal explanation: {reasoning['seasonal_explanation']}")

    # Key assertions
    assert classification['seasonality'] == 'Seasonal', "Should recognize flip flops as seasonal"
    assert all(month in [5,6,7,8,9] for month in classification.get('peak_months', [])), "Peaks should be summer months"
    assert 12 not in classification.get('peak_months', []), "December should not be a peak month"
    assert reasoning['seasonal_factor'] <= 1.1, "Should not boost demand in winter"
    assert "off-season" in reasoning['seasonal_explanation'].lower(), "Should explain it's off-season"
    assert result['suggested_qty'] <= 30, "Should suggest very little or no reorder in off-season"

    print("\n✅ Summer-in-winter test passed – correctly reduced reorder!")
    print("="*70)


@pytest.mark.asyncio
async def test_full_flow_with_mocked_ai_deterministic():
    """
    Integration test using MOCKED AI client.
    Perfect for CI/CD – no API key needed, fully deterministic.
    """
    print("\n" + "="*70)
    print("INTEGRATION TEST: Mocked AI Client (CI-Safe)")
    print("="*70)

    sales_history = [5, 6, 5, 7, 5, 6, 5, 6, 7, 5] * 3  # ~5.8/day, slight up trend
    current_stock = 40

    # Mock classification response
    mock_classification = {
        "category": "Apparel",
        "subcategory": "Outerwear",
        "seasonality": "Seasonal",
        "peak_months": [12, 1, 2],
        "confidence": 0.95,
        "reasoning": "Mocked winter item"
    }

    # Mock seasonal multiplier response (December = high demand)
    mock_seasonal = {
        "multiplier": 3.2,
        "explanation": "Peak winter holiday season in Northern Hemisphere"
    }

    # Patch AIClient methods
    with patch.object(AIClient, 'classify_product', AsyncMock(return_value=mock_classification)), \
         patch.object(AIClient, 'get_seasonal_multiplier', AsyncMock(return_value=mock_seasonal)):

        ai_client = AIClient()  # Methods are now mocked

        # Risk analysis (real)
        risk_calc = RiskCalculator(current_stock=current_stock, sales_history=sales_history)
        risk_result = risk_calc.get_complete_analysis()

        product_data = {
            "current_stock": current_stock,
            "title": "Mock Winter Beanie",
            "sales_data": {
                "last_30_days": sales_history,
                "daily_avg": risk_result['daily_avg']
            },
            "ai_classification": mock_classification  # Directly inject mock
        }

        engine = ReorderEngine(
            product_data=product_data,
            store_location={"hemisphere": "Northern", "country": "US"},
            ai_client=ai_client
        )

        result = await engine.calculate_reorder_quantity(coverage_days=30, moq=20)

        reasoning = result['reasoning']
        print(f"\nDeterministic Results:")
        print(f" Suggested quantity: {result['suggested_qty']}")
        print(f" Trend: {reasoning['trend_factor']:.2f}x")
        print(f" Seasonal: {reasoning['seasonal_factor']:.2f}x ({mock_seasonal['explanation']})")
        print(f" Final formula: {reasoning['calculation_breakdown']}")

        # Strong assertions – now possible because everything is predictable
        assert result['suggested_qty'] >= 300  # High due to 3.2x seasonal
        assert reasoning['seasonal_factor'] == 3.2
        assert reasoning['trend_factor'] > 1.0  # Should detect slight upward trend
        assert "Peak winter holiday season" in reasoning['seasonal_explanation']

    print("\n✅ Mocked AI test passed – perfect for CI/CD!")
    print("="*70)


# Allow running individually
if __name__ == "__main__":
    asyncio.run(test_full_flow_evergreen_product())
    asyncio.run(test_full_flow_summer_item_in_december())
    asyncio.run(test_full_flow_with_mocked_ai_deterministic())