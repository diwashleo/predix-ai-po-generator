"""
Reorder Engine - Smart quantity calculator.
Combines risk calculation + AI intelligence to suggest optimal reorder quantities.

This is YOUR core business logic - the "brain" of the product.
"""

from typing import Dict, Optional
from datetime import datetime
from app.services.calculation.risk import RiskCalculator
from app.services.ai.client import AIClient


class ReorderEngine:
    """
    Calculate smart reorder quantities using:
    - Sales trends (Risk Calculator)
    - AI seasonality detection
    - Safety stock (volatility-based)
    - Business constraints (MOQ, lead time)
    """
    
    def __init__(
        self,
        product_data: Dict,
        store_location: Dict,
        ai_client: Optional[AIClient] = None
    ):
        """
        Initialize reorder engine.
        
        Args:
            product_data: Product info including stock, sales_data, ai_classification, title
            store_location: Store location with hemisphere, country
            ai_client: AI client instance (creates new one if not provided)
        """
        self.product = product_data
        self.location = store_location
        self.ai_client = ai_client or AIClient()
    
    async def calculate_reorder_quantity(
        self,
        coverage_days: int = 30,
        lead_time_days: Optional[int] = None,
        moq: Optional[int] = None
    ) -> Dict:
        """
        Main calculation method - generates smart reorder suggestion.
        
        Args:
            coverage_days: Target days of stock to maintain (default: 30)
            lead_time_days: Vendor lead time (optional, for urgency calculation)
            moq: Minimum order quantity (optional, applies constraint)
            
        Returns:
            Dict with suggested_qty, reasoning, and confidence
        """
        
        # Step 1: Get risk analysis from sales data
        print(f"📊 Step 1: Analyzing sales trends...")
        risk_analysis = self._get_risk_analysis()
        
        base_sales = risk_analysis['daily_avg']
        trend_factor = risk_analysis['trend_factor']
        volatility = risk_analysis['volatility']
        
        print(f"   Base sales: {base_sales:.2f}/day")
        print(f"   Trend: {trend_factor:.2f}x")
        print(f"   Volatility: {volatility:.2f}")
        
        # Step 2: Get seasonal multiplier from AI
        print(f"🤖 Step 2: Calculating seasonal multiplier...")
        seasonal_result = await self._get_seasonal_multiplier()
        seasonal_factor = seasonal_result['multiplier']
        seasonal_explanation = seasonal_result['explanation']
        
        print(f"   Seasonal: {seasonal_factor:.2f}x")
        print(f"   Reason: {seasonal_explanation}")
        
        # Step 3: Calculate safety stock based on volatility
        print(f"🛡️  Step 3: Calculating safety stock...")
        safety_result = self._calculate_safety_stock(base_sales, volatility)
        safety_stock = safety_result['stock']
        safety_explanation = safety_result['explanation']
        
        print(f"   Safety stock: {safety_stock:.0f} units")
        
        # Step 4: Apply main formula
        print(f"🧮 Step 4: Applying reorder formula...")
        
        # Formula: (base × trend × seasonal × coverage) + safety - current_stock
        calculated_qty = (
            base_sales *
            trend_factor *
            seasonal_factor *
            coverage_days
        ) + safety_stock - self.product['current_stock']
        
        print(f"   Raw calculation: {calculated_qty:.0f} units")
        
        # Step 5: Apply business constraints
        print(f"⚙️  Step 5: Applying constraints...")
        final_qty = self._apply_constraints(calculated_qty, moq)
        
        print(f"   Final quantity: {final_qty} units")
        
        # Step 6: Build detailed reasoning
        trend_explanation = self._explain_trend(trend_factor)
        calculation_breakdown = self._format_calculation_breakdown(
            base_sales,
            trend_factor,
            seasonal_factor,
            safety_stock,
            coverage_days
        )
        
        reasoning = {
            "base_sales": round(base_sales, 2),
            "trend_factor": round(trend_factor, 2),
            "trend_explanation": trend_explanation,
            "seasonal_factor": round(seasonal_factor, 2),
            "seasonal_explanation": seasonal_explanation,
            "safety_stock": round(safety_stock, 0),
            "safety_explanation": safety_explanation,
            "coverage_days": coverage_days,
            "current_stock": self.product['current_stock'],
            "final_quantity": final_qty,
            "calculation_breakdown": calculation_breakdown
        }
        
        # Step 7: Determine confidence level
        confidence = "Low" if risk_analysis['low_confidence'] else "High"
        
        print(f"✅ Reorder calculation complete!")
        print(f"   Suggested: {final_qty} units (confidence: {confidence})")
        
        return {
            "suggested_qty": final_qty,
            "reasoning": reasoning,
            "confidence": confidence
        }
    
    def _get_risk_analysis(self) -> Dict:
        """
        Get risk analysis using RiskCalculator.
        """
        sales_history = self.product['sales_data']['last_30_days']
        current_stock = self.product['current_stock']
        
        calc = RiskCalculator(
            current_stock=current_stock,
            sales_history=sales_history
        )
        
        return calc.get_complete_analysis()
    
    async def _get_seasonal_multiplier(self) -> Dict:
        """
        Get seasonal multiplier using AI.
        """
        classification = self.product.get('ai_classification')
        
        # If no classification, return neutral multiplier
        if not classification:
            return {
                "multiplier": 1.0,
                "explanation": "No AI classification available (using neutral multiplier)"
            }
        
        # Get current month
        current_month = datetime.now().month
        
        # Get seasonal multiplier from AI
        return await self.ai_client.get_seasonal_multiplier(
            product_classification=classification,
            current_month=current_month,
            store_location=self.location
        )
    
    def _calculate_safety_stock(
        self,
        base_sales: float,
        volatility: float
    ) -> Dict:
        """
        Calculate safety stock based on sales volatility.
        
        Args:
            base_sales: Average daily sales
            volatility: Sales volatility (coefficient of variation)
            
        Returns:
            Dict with safety stock units and explanation
        """
        # Determine safety days based on volatility
        if volatility < 0.3:
            safety_days = 5
            explanation = "Low sales volatility (stable demand pattern)"
        elif volatility < 0.5:
            safety_days = 7
            explanation = "Moderate sales volatility"
        else:
            safety_days = 10
            explanation = "High sales volatility (unpredictable demand)"
        
        safety_stock = base_sales * safety_days
        
        return {
            "stock": safety_stock,
            "explanation": explanation,
            "days": safety_days
        }
    
    def _apply_constraints(
        self,
        calculated_qty: float,
        moq: Optional[int]
    ) -> int:
        """
        Apply business constraints to calculated quantity.
        
        Args:
            calculated_qty: Raw calculated quantity
            moq: Minimum order quantity (optional)
            
        Returns:
            Final quantity as integer
        """
        # Don't suggest negative quantities
        if calculated_qty <= 0:
            return 0
        
        # Apply MOQ if provided
        if moq and calculated_qty < moq:
            return moq
        
        # Round intelligently based on quantity size
        if calculated_qty < 20:
            # Small quantities: round to nearest 1
            return int(round(calculated_qty))
        elif calculated_qty < 100:
            # Medium quantities: round to nearest 5
            return int(round(calculated_qty / 5) * 5)
        else:
            # Large quantities: round to nearest 10
            return int(round(calculated_qty / 10) * 10)
    
    def _explain_trend(self, trend_factor: float) -> str:
        """
        Generate human-readable trend explanation.
        
        Args:
            trend_factor: Trend factor (0.8 to 1.3)
            
        Returns:
            Explanation string
        """
        if trend_factor > 1.1:
            pct = round((trend_factor - 1) * 100)
            return f"Sales trending up {pct}% (increased quantity accordingly)"
        elif trend_factor < 0.9:
            pct = round((1 - trend_factor) * 100)
            return f"Sales trending down {pct}% (decreased quantity accordingly)"
        else:
            return "Sales stable (no trend adjustment needed)"
    
    def _format_calculation_breakdown(
        self,
        base_sales: float,
        trend: float,
        seasonal: float,
        safety: float,
        coverage: int
    ) -> str:
        """
        Format calculation as human-readable string.
        
        Args:
            base_sales: Daily average sales
            trend: Trend factor
            seasonal: Seasonal multiplier
            safety: Safety stock units
            coverage: Coverage days
            
        Returns:
            Formatted calculation string
        """
        return (
            f"({base_sales:.1f} daily sales × "
            f"{trend:.2f} trend × "
            f"{seasonal:.2f} seasonal × "
            f"{coverage} days) + "
            f"{safety:.0f} safety stock"
        )