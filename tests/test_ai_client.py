"""
Tests for AI Client.
Run with: pytest tests/test_ai_client.py -v

Note: Requires valid Groq API key in .env
"""

import pytest
import asyncio
from app.services.ai.client import AIClient


@pytest.mark.asyncio
async def test_groq_connection():
    """Test basic Groq connection"""
    client = AIClient(provider="groq")
    
    response = await client.chat_completion(
        prompt="Say 'Hello, I am working!' in exactly those words.",
        temperature=0.1,
        max_tokens=20
    )
    
    print(f"\n✅ Groq connection test:")
    print(f"   Response: {response}")
    
    assert len(response) > 0
    assert "working" in response.lower() or "hello" in response.lower()


@pytest.mark.asyncio
async def test_classify_winter_jacket():
    """Test product classification - Winter jacket (seasonal)"""
    client = AIClient(provider="groq")
    
    result = await client.classify_product(
        title="Winter Parka - Insulated Waterproof Jacket",
        description="Heavy-duty winter jacket for extreme cold",
        tags=["winter", "outerwear", "jacket"]
    )
    
    print(f"\n✅ Winter Jacket Classification:")
    print(f"   Category: {result['category']}")
    print(f"   Subcategory: {result['subcategory']}")
    print(f"   Seasonality: {result['seasonality']}")
    print(f"   Peak months: {result['peak_months']}")
    print(f"   Confidence: {result['confidence']}")
    print(f"   Reasoning: {result['reasoning']}")
    
    assert result['seasonality'] == 'Seasonal'
    assert 12 in result['peak_months'] or 1 in result['peak_months']  # Winter months
    assert result['confidence'] > 0.7


@pytest.mark.asyncio
async def test_classify_phone_case():
    """Test product classification - Phone case (evergreen)"""
    client = AIClient(provider="groq")
    
    result = await client.classify_product(
        title="iPhone 15 Pro Clear Case",
        description="Protective clear case for iPhone",
        tags=["electronics", "accessories", "phone"]
    )
    
    print(f"\n✅ Phone Case Classification:")
    print(f"   Category: {result['category']}")
    print(f"   Seasonality: {result['seasonality']}")
    print(f"   Peak months: {result['peak_months']}")
    
    assert result['seasonality'] == 'Evergreen'
    assert len(result['peak_months']) == 0


@pytest.mark.asyncio
async def test_classify_christmas_decoration():
    """Test product classification - Christmas decoration (highly seasonal)"""
    client = AIClient(provider="groq")
    
    result = await client.classify_product(
        title="Christmas Tree Ornaments - Set of 24",
        description="Beautiful holiday ornaments for Christmas tree",
        tags=["christmas", "holiday", "decoration"]
    )
    
    print(f"\n✅ Christmas Decoration Classification:")
    print(f"   Category: {result['category']}")
    print(f"   Seasonality: {result['seasonality']}")
    print(f"   Peak months: {result['peak_months']}")
    
    assert result['seasonality'] == 'Seasonal'
    assert 12 in result['peak_months']  # December


@pytest.mark.asyncio
async def test_seasonal_multiplier_peak():
    """Test seasonal multiplier during peak season"""
    client = AIClient(provider="groq")
    
    classification = {
        "category": "Apparel",
        "seasonality": "Seasonal",
        "peak_months": [11, 12, 1, 2]  # Winter months
    }
    
    result = await client.get_seasonal_multiplier(
        product_classification=classification,
        current_month=12,  # December (peak)
        store_location={"hemisphere": "Northern"}
    )
    
    print(f"\n✅ Peak Season Multiplier:")
    print(f"   Multiplier: {result['multiplier']}x")
    print(f"   Explanation: {result['explanation']}")
    
    assert result['multiplier'] == 2.0  # Peak season


@pytest.mark.asyncio
async def test_seasonal_multiplier_approaching():
    """Test seasonal multiplier when approaching peak"""
    client = AIClient(provider="groq")
    
    classification = {
        "category": "Apparel",
        "seasonality": "Seasonal",
        "peak_months": [12, 1, 2]  # Winter months
    }
    
    result = await client.get_seasonal_multiplier(
        product_classification=classification,
        current_month=11,  # November (approaching December peak)
        store_location={"hemisphere": "Northern"}
    )
    
    print(f"\n✅ Approaching Peak Multiplier:")
    print(f"   Multiplier: {result['multiplier']}x")
    print(f"   Explanation: {result['explanation']}")
    
    assert result['multiplier'] == 1.5  # Approaching peak


@pytest.mark.asyncio
async def test_seasonal_multiplier_off_season():
    """Test seasonal multiplier during off-season"""
    client = AIClient(provider="groq")
    
    classification = {
        "category": "Apparel",
        "seasonality": "Seasonal",
        "peak_months": [12, 1, 2]  # Winter months
    }
    
    result = await client.get_seasonal_multiplier(
        product_classification=classification,
        current_month=7,  # July (summer - off season)
        store_location={"hemisphere": "Northern"}
    )
    
    print(f"\n✅ Off-Season Multiplier:")
    print(f"   Multiplier: {result['multiplier']}x")
    print(f"   Explanation: {result['explanation']}")
    
    assert result['multiplier'] == 1.0  # Off-season


@pytest.mark.asyncio
async def test_chat_explanation():
    """Test chat explanation generation"""
    client = AIClient(provider="groq")
    
    draft_reasoning = {
        "base_sales": 12.0,
        "trend_factor": 1.4,
        "trend_explanation": "Sales up 40% from last month",
        "seasonal_factor": 2.2,
        "seasonal_explanation": "Peak December season for Christmas products",
        "safety_stock": 70,
        "safety_explanation": "High sales volatility detected",
        "coverage_days": 30,
        "final_quantity": 450
    }
    
    product_data = {
        "title": "Christmas Ornaments Set",
        "current_stock": 50
    }
    
    response = await client.explain_draft_reasoning(
        user_question="Why is the quantity so high?",
        draft_reasoning=draft_reasoning,
        product_data=product_data
    )
    
    print(f"\n✅ Chat Explanation:")
    print(f"   {response}")
    
    assert len(response) > 50  # Should be a substantial explanation
    assert "450" in response or "12" in response  # Should mention specific numbers


if __name__ == "__main__":
    print("Running AI Client tests with Groq...")
    print("="*60)
    
    asyncio.run(test_groq_connection())
    asyncio.run(test_classify_winter_jacket())
    asyncio.run(test_classify_phone_case())
    asyncio.run(test_classify_christmas_decoration())
    asyncio.run(test_seasonal_multiplier_peak())
    asyncio.run(test_seasonal_multiplier_approaching())
    asyncio.run(test_seasonal_multiplier_off_season())
    asyncio.run(test_chat_explanation())
    
    print("\n" + "="*60)
    print("✅ All AI Client tests completed!")
    print("="*60)