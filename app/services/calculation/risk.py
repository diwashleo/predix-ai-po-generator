# app/services/calculation/risk.py
from typing import Dict, List, Optional
import statistics
from app.config import settings  # ← ADD THIS IMPORT


class RiskCalculator:
    """
    Calculate inventory risk levels.
    
    Input: Current stock + sales history
    Output: Risk analysis (days left, risk level, trends, etc.)
    """
    
    def __init__(
        self,
        current_stock: int,
        sales_history: List[int],
        threshold_high: int = None,  # ← Make optional
        threshold_medium: int = None  # ← Make optional
    ):
        """
        Initialize risk calculator.
        
        Args:
            current_stock: Current inventory units
            sales_history: List of daily sales (last 30 days)
            threshold_high: Days left for "High" risk (default: from config)
            threshold_medium: Days left for "Medium" risk (default: from config)
        """
        self.current_stock = current_stock
        self.sales_history = sales_history
        
        # ← USE CONFIG VALUES AS DEFAULTS
        self.threshold_high = threshold_high if threshold_high is not None else settings.RISK_THRESHOLD_HIGH
        self.threshold_medium = threshold_medium if threshold_medium is not None else settings.RISK_THRESHOLD_MEDIUM
    
    def calculate_daily_average(self) -> float:
        """
        Calculate weighted daily average sales.
        Recent 7 days are weighted 2x more than older days.
        
        Returns:
            Weighted average daily sales
        """
        if not self.sales_history or len(self.sales_history) == 0:
            return 0.0
        
        # Split into recent and older
        recent_7 = self.sales_history[-7:] if len(self.sales_history) >= 7 else self.sales_history
        older_days = self.sales_history[:-7] if len(self.sales_history) > 7 else []
        
        # Assign weights: recent = 2, older = 1
        weights_recent = [2] * len(recent_7)
        weights_older = [1] * len(older_days)
        
        # Combine
        all_values = older_days + recent_7
        all_weights = weights_older + weights_recent
        
        # Calculate weighted average
        if len(all_values) == 0:
            return 0.0
        
        weighted_sum = sum(value * weight for value, weight in zip(all_values, all_weights))
        total_weight = sum(all_weights)
        
        return weighted_sum / total_weight if total_weight > 0 else 0.0
    
    def calculate_days_left(self) -> float:
        """
        Calculate days until stockout at current sales rate.
        
        Returns:
            Days until inventory reaches zero
        """
        daily_avg = self.calculate_daily_average()
        
        if daily_avg == 0:
            return float('inf')  # Never runs out if no sales
        
        return self.current_stock / daily_avg
    
    def get_risk_level(self) -> str:
        """
        Determine risk level based on days left.
        
        Returns:
            "High" | "Medium" | "Safe"
        """
        days_left = self.calculate_days_left()
        
        if days_left <= self.threshold_high:
            return "High"
        elif days_left <= self.threshold_medium:
            return "Medium"
        else:
            return "Safe"
    
    def calculate_trend_factor(self) -> float:
        """
        Calculate sales trend: recent vs historical.
        
        Returns:
            Trend factor (0.8 to 1.3)
            > 1.0 = sales increasing
            < 1.0 = sales decreasing
            = 1.0 = sales stable
        """
        if len(self.sales_history) < 14:
            return 1.0  # Not enough data
        
        # Last 7 days
        last_7 = self.sales_history[-7:]
        last_7_avg = sum(last_7) / len(last_7) if last_7 else 0
        
        # Previous 23 days (or available)
        if len(self.sales_history) >= 30:
            prev_days = self.sales_history[-30:-7]
        else:
            prev_days = self.sales_history[:-7]
        
        prev_avg = sum(prev_days) / len(prev_days) if prev_days else 0
        
        if prev_avg == 0:
            return 1.0
        
        # Calculate trend
        trend = last_7_avg / prev_avg
        
        # Clamp between 0.8 and 1.3 to avoid over-reaction
        return max(0.8, min(1.3, trend))
    
    def calculate_volatility(self) -> float:
        """
        Calculate sales volatility (coefficient of variation).
        
        Returns:
            Volatility (0.0 to 1.0+)
            < 0.3 = low (stable)
            0.3-0.5 = medium
            > 0.5 = high (unpredictable)
        """
        if len(self.sales_history) < 7:
            return 0.0  # Not enough data
        
        mean = statistics.mean(self.sales_history)
        if mean == 0:
            return 0.0
        
        stdev = statistics.stdev(self.sales_history)
        return stdev / mean
    
    def is_low_confidence(self) -> bool:
        """
        Determine if prediction confidence is low.
        
        Returns:
            True if low confidence, False otherwise
        """
        daily_avg = self.calculate_daily_average()
        
        # Reason 1: Very low sales (use config)
        if daily_avg < settings.LOW_CONFIDENCE_MIN_SALES:  # ← FROM CONFIG
            return True
        
        # Reason 2: Insufficient data (use config)
        if len(self.sales_history) < settings.LOW_CONFIDENCE_MIN_DAYS:  # ← FROM CONFIG
            return True
        
        # Reason 3: High volatility (use config)
        if self.calculate_volatility() > settings.LOW_CONFIDENCE_MAX_VOLATILITY:  # ← FROM CONFIG
            return True
        
        return False
    
    def get_complete_analysis(self) -> Dict:
        """
        Get full risk analysis.
        
        Returns:
            Dictionary with all risk metrics
        """
        return {
            "daily_avg": round(self.calculate_daily_average(), 2),
            "days_left": round(self.calculate_days_left(), 2),
            "risk_level": self.get_risk_level(),
            "trend_factor": round(self.calculate_trend_factor(), 2),
            "volatility": round(self.calculate_volatility(), 2),
            "low_confidence": self.is_low_confidence(),
        }