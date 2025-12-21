"""
Tests for Risk Calculator.
Run with: pytest tests/test_risk_calculator.py -v
"""

import pytest
from app.services.calculation.risk import RiskCalculator


def test_high_risk():
    """Test high risk scenario (< 7 days left)"""
    # 20 units, selling ~3/day = ~7 days left
    sales = [3, 2, 4, 3, 2, 3, 4] * 4  # 28 days
    
    calc = RiskCalculator(current_stock=20, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n📊 High Risk Test:")
    print(f"   Days left: {result['days_left']}")
    print(f"   Risk level: {result['risk_level']}")
    
    assert result['risk_level'] == "High"
    assert result['days_left'] <= 7
    print("   ✓ Test passed!")


def test_medium_risk():
    """Test medium risk scenario (8-14 days left)"""
    # 50 units, selling ~5/day = 10 days left
    sales = [5, 4, 6, 5, 4, 5, 6] * 4
    
    calc = RiskCalculator(current_stock=50, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n📊 Medium Risk Test:")
    print(f"   Days left: {result['days_left']}")
    print(f"   Risk level: {result['risk_level']}")
    
    assert result['risk_level'] == "Medium"
    assert 7 < result['days_left'] <= 14
    print("   ✓ Test passed!")


def test_safe():
    """Test safe scenario (> 14 days left)"""
    # 200 units, selling ~5/day = 40 days left
    sales = [5, 4, 6, 5, 4, 5, 6] * 4
    
    calc = RiskCalculator(current_stock=200, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n📊 Safe Test:")
    print(f"   Days left: {result['days_left']}")
    print(f"   Risk level: {result['risk_level']}")
    
    assert result['risk_level'] == "Safe"
    assert result['days_left'] > 14
    print("   ✓ Test passed!")


def test_trend_up():
    """Test upward trend detection"""
    # Sales increasing over time
    sales = [2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8]
    
    calc = RiskCalculator(current_stock=50, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n📈 Trend Up Test:")
    print(f"   Trend factor: {result['trend_factor']}")
    
    assert result['trend_factor'] > 1.0  # Trending up
    print("   ✓ Test passed!")


def test_trend_down():
    """Test downward trend detection"""
    # Sales decreasing over time
    sales = [8, 8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 3, 2, 2]
    
    calc = RiskCalculator(current_stock=50, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n📉 Trend Down Test:")
    print(f"   Trend factor: {result['trend_factor']}")
    
    assert result['trend_factor'] < 1.0  # Trending down
    print("   ✓ Test passed!")


def test_low_confidence():
    """Test low confidence detection"""
    # Very low sales (< 0.5/day)
    sales = [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0]
    
    calc = RiskCalculator(current_stock=10, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n⚠️  Low Confidence Test:")
    print(f"   Low confidence: {result['low_confidence']}")
    print(f"   Daily avg: {result['daily_avg']}")
    
    assert result['low_confidence'] == True
    print("   ✓ Test passed!")


def test_zero_sales():
    """Test handling of zero sales"""
    sales = [0] * 30
    
    calc = RiskCalculator(current_stock=100, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n🚫 Zero Sales Test:")
    print(f"   Days left: {result['days_left']}")
    print(f"   Risk level: {result['risk_level']}")
    
    assert result['days_left'] == float('inf')
    assert result['risk_level'] == "Safe"
    print("   ✓ Test passed!")


def test_insufficient_data():
    """Test handling of insufficient data"""
    sales = [5, 4, 6]  # Only 3 days
    
    calc = RiskCalculator(current_stock=50, sales_history=sales)
    result = calc.get_complete_analysis()
    
    print(f"\n📉 Insufficient Data Test:")
    print(f"   Low confidence: {result['low_confidence']}")
    
    assert result['low_confidence'] == True
    print("   ✓ Test passed!")


if __name__ == "__main__":
    # Run all tests
    test_high_risk()
    test_medium_risk()
    test_safe()
    test_trend_up()
    test_trend_down()
    test_low_confidence()
    test_zero_sales()
    test_insufficient_data()
    
    print("\n" + "="*50)
    print("✅ All Risk Calculator tests passed!")
    print("="*50)