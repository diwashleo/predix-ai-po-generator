"""
app/services/calculation/reorder.py
Reorder Engine - Smart quantity calculator.
Combines risk calculation + AI intelligence to suggest optimal reorder quantities.

This is YOUR core business logic - the "brain" of the product.
"""

from typing import Dict, Optional
from datetime import datetime
from app.services.calculation.risk import RiskCalculator
from app.services.ai.client import AIClient
from app.config import settings  # ← ADD THIS IMPORT
import math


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
        coverage_days: int = None,  # ← Make optional
        lead_time_days: int = 10,
        moq: Optional[int] = None,
        service_level: float = None  # ← Make optional
    ) -> Dict:
        """
        Main calculation method - generates smart reorder suggestion.
        
        Args:
            coverage_days: Target days of stock to maintain (default: from config)
            lead_time_days: Vendor lead time (optional, for urgency calculation)
            moq: Minimum order quantity (optional, applies constraint)
            service_level: Target service level (default: from config)
            
        Returns:
            Dict with suggested_qty, reasoning, and confidence
        """
        
        # ← USE CONFIG DEFAULTS
        if coverage_days is None:
            coverage_days = settings.DEFAULT_COVERAGE_DAYS
        if service_level is None:
            service_level = settings.DEFAULT_SERVICE_LEVEL
        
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
        safety_result = self._calculate_safety_stock(base_sales, volatility, lead_time_days=lead_time_days, service_level=service_level)
        safety_stock = safety_result['stock']
        safety_explanation = safety_result['explanation']
        
        print(f"   Safety stock: {safety_stock:.1f} units ({safety_result['days']:.1f} days)")
        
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
        volatility: float,
        lead_time_days: int = 10,
        service_level: float = None  # ← Make optional
    ) -> Dict:
        """
        Calculate safety stock using statistical approach.
        
        Safety stock accounts for demand variability during lead time.
        Uses service level approach for statistically valid buffer.
        
        Args:
            base_sales: Average daily sales
            volatility: Sales volatility (coefficient of variation = stdev/mean)
            lead_time_days: Vendor lead time in days (default: 14)
            service_level: Target service level (default: from config)
            
        Returns:
            Dict with safety stock units and explanation
        """
        
        # ← USE CONFIG DEFAULT
        if service_level is None:
            service_level = settings.DEFAULT_SERVICE_LEVEL
        
        # Z-scores for common service levels
        z_scores = {
            0.85: 1.04,  # 85% - accept more stockout risk
            0.90: 1.28,  # 90%
            0.95: 1.65,  # 95% - recommended default
            0.98: 2.05,  # 98%
            0.99: 2.33   # 99% - very conservative
        }
        
        z_score = z_scores.get(service_level, 1.65)  # Default to 95%
        
        # Calculate standard deviation from volatility
        # volatility = stdev / mean, so stdev = volatility * mean
        stdev_daily_sales = volatility * base_sales
        
        # Lead time demand variability
        # Standard deviation compounds over time by sqrt(time)
        lead_time_stdev = stdev_daily_sales * math.sqrt(lead_time_days)
        
        # Calculate safety stock
        safety_stock_units = z_score * lead_time_stdev
        
        # Calculate equivalent days of coverage
        safety_days = safety_stock_units / base_sales if base_sales > 0 else 0
        
        # Cap safety stock at reasonable bounds (use config)
        max_safety_days = settings.SAFETY_STOCK_MAX_DAYS  # ← FROM CONFIG
        min_safety_days = settings.SAFETY_STOCK_MIN_DAYS  # ← FROM CONFIG
        
        if safety_days > max_safety_days:
            safety_stock_units = base_sales * max_safety_days
            safety_days = max_safety_days
            capped = True
        elif safety_days < min_safety_days:
            safety_stock_units = base_sales * min_safety_days
            safety_days = min_safety_days
            capped = True
        else:
            capped = False
        
        # Generate explanation (use config thresholds)
        confidence_pct = int(service_level * 100)
        
        # ← USE CONFIG THRESHOLDS
        if volatility < settings.VOLATILITY_THRESHOLD_LOW:
            volatility_desc = "very stable"
        elif volatility < settings.VOLATILITY_THRESHOLD_HIGH:
            volatility_desc = "moderately variable"
        else:
            volatility_desc = "highly unpredictable"
        
        explanation = (
            f"Demand is {volatility_desc} (volatility: {volatility:.2f}). "
            f"Safety stock provides {confidence_pct}% confidence of no stockout "
            f"during {lead_time_days}-day lead time"
        )
        
        if capped:
            explanation += f" (capped at {safety_days:.0f} days for practicality)"
        
        return {
            "stock": round(safety_stock_units, 1),
            "explanation": explanation,
            "days": round(safety_days, 1),
            "volatility": volatility,
            "service_level": service_level,
            "lead_time_days": lead_time_days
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
        
        # Round intelligently based on quantity size (use config)
        if calculated_qty < settings.ROUND_THRESHOLD_SMALL:  # ← FROM CONFIG
            # Small quantities: round to nearest 1
            return int(round(calculated_qty))
        elif calculated_qty < settings.ROUND_THRESHOLD_MEDIUM:  # ← FROM CONFIG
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