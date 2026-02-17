"""
app/services/ai/client.py
AI Client - Unified interface for different AI providers.
Supports: Groq (testing), Anthropic Claude (production)
"""

from typing import Dict, List, Optional
import json
from app.config import settings


class AIClient:
    """
    Unified AI client that works with multiple providers.
    Switch between Groq (free testing) and Claude (production).
    """
    
    def __init__(self, provider: Optional[str] = None):
        """
        Initialize AI client with specified provider.
        
        Args:
            provider: "groq" or "anthropic" (defaults to settings.AI_PROVIDER)
        """
        self.provider = provider or settings.AI_PROVIDER
        
        if self.provider == "groq":
            from groq import Groq
            self.client = Groq(api_key=settings.GROQ_API_KEY)
            self.model = settings.GROQ_MODEL
        elif self.provider == "anthropic":
            from anthropic import Anthropic
            self.client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            self.model = settings.ANTHROPIC_MODEL
        else:
            raise ValueError(f"Unknown AI provider: {self.provider}")
        
        print(f"🤖 AI Client initialized with {self.provider} ({self.model})")
    
    async def chat_completion(
        self, 
        prompt: str, 
        temperature: float = 0.3,
        max_tokens: int = 1000
    ) -> str:
        """
        Generic chat completion method.
        Works with both Groq and Anthropic.
        
        Args:
            prompt: The prompt to send to AI
            temperature: Creativity (0.0 = deterministic, 1.0 = creative)
            max_tokens: Maximum response length
            
        Returns:
            AI response as string
        """
        try:
            if self.provider == "groq":
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "user", "content": prompt}
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                return response.choices[0].message.content
            
            elif self.provider == "anthropic":
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    messages=[
                        {"role": "user", "content": prompt}
                    ]
                )
                return response.content[0].text
            
        except Exception as e:
            print(f"❌ AI API Error: {e}")
            raise
    
    async def classify_product(
        self,
        title: str,
        description: str = "",
        tags: List[str] = []
    ) -> Dict:
        """
        Classify product and determine seasonality.
        
        Args:
            title: Product title
            description: Product description
            tags: Product tags/labels
            
        Returns:
            Classification dict with category, seasonality, etc.
        """
        prompt = f"""Analyze this product and classify it:

Product: {title}
Description: {description}
Tags: {', '.join(tags) if tags else 'None'}

Return ONLY a JSON object with these exact fields:
- category: One of [Apparel, Electronics, Home, Beauty, Food, Toys, Sports, Other]
- subcategory: More specific category (string)
- seasonality: "Seasonal" or "Evergreen"
- peak_months: Array of month numbers (1-12) if seasonal, empty array if evergreen
- confidence: Number between 0 and 1
- reasoning: Brief explanation (one sentence)

Examples:
- Winter jacket → {{"category": "Apparel", "subcategory": "Outerwear", "seasonality": "Seasonal", "peak_months": [10,11,12,1,2], "confidence": 0.95, "reasoning": "Winter apparel peaks in cold months"}}
- Phone case → {{"category": "Electronics", "subcategory": "Accessories", "seasonality": "Evergreen", "peak_months": [], "confidence": 0.9, "reasoning": "Phone accessories sell year-round"}}
- Christmas tree → {{"category": "Home", "subcategory": "Holiday Decor", "seasonality": "Seasonal", "peak_months": [11,12], "confidence": 0.98, "reasoning": "Christmas decorations peak in November-December"}}
- Sunscreen → {{"category": "Beauty", "subcategory": "Sun Care", "seasonality": "Seasonal", "peak_months": [4,5,6,7,8], "confidence": 0.92, "reasoning": "Sun protection peaks in summer months"}}

Return ONLY valid JSON, no markdown, no explanation:"""

        try:
            response = await self.chat_completion(
                prompt=prompt,
                temperature=0.3,
                max_tokens=500
            )
            
            # Clean response (remove markdown if present)
            response_clean = response.strip()
            if response_clean.startswith("```"):
                lines = response_clean.split("\n")
                response_clean = "\n".join(lines[1:-1])
                if response_clean.startswith("json"):
                    response_clean = response_clean[4:].strip()
            
            # Parse JSON
            classification = json.loads(response_clean)
            
            # Validate required fields
            required_fields = ["category", "subcategory", "seasonality", "peak_months", "confidence", "reasoning"]
            for field in required_fields:
                if field not in classification:
                    raise ValueError(f"Missing required field: {field}")
            
            return classification
            
        except json.JSONDecodeError as e:
            print(f"❌ Failed to parse AI response as JSON: {response}")
            print(f"   Error: {e}")
            return {
                "category": "Other",
                "subcategory": "Unknown",
                "seasonality": "Evergreen",
                "peak_months": [],
                "confidence": 0.5,
                "reasoning": "Classification failed - using fallback"
            }
        except Exception as e:
            print(f"❌ Product classification error: {e}")
            return {
                "category": "Other",
                "subcategory": "Unknown",
                "seasonality": "Evergreen",
                "peak_months": [],
                "confidence": 0.5,
                "reasoning": f"Error: {str(e)}"
            }
    
    async def get_seasonal_multiplier(
        self,
        product_classification: Dict,
        current_month: int,
        store_location: Dict
    ) -> Dict:
        """
        Determine seasonal multiplier for reorder quantity.
        
        Args:
            product_classification: Classification from classify_product()
            current_month: Current month (1-12)
            store_location: Store location dict with hemisphere
            
        Returns:
            Dict with multiplier and explanation
        """
        seasonality = product_classification.get("seasonality", "Evergreen")
        peak_months = product_classification.get("peak_months", [])
        hemisphere = store_location.get("hemisphere", "Northern")
        
        # If evergreen, no seasonality
        if seasonality == "Evergreen" or not peak_months:
            return {
                "multiplier": 1.0,
                "explanation": "Product is evergreen (year-round sales)"
            }
        
        # Adjust peak months for Southern hemisphere
        if hemisphere == "Southern":
            peak_months = [(m + 6 - 1) % 12 + 1 for m in peak_months]
        
        # Check if current month is peak
        if current_month in peak_months:
            return {
                "multiplier": 2.0,
                "explanation": f"Peak season for this product ({hemisphere} hemisphere, month {current_month})"
            }
        
        # Check if approaching peak (next month)
        next_month = (current_month % 12) + 1
        if next_month in peak_months:
            return {
                "multiplier": 1.5,
                "explanation": f"Approaching peak season (next month is peak in {hemisphere} hemisphere)"
            }
        
        # Off-season
        return {
            "multiplier": 1.0,
            "explanation": f"Off-season for this product ({hemisphere} hemisphere)"
        }
    
    async def explain_inventory_reasoning(
        self,
        user_question: str,
        product_data: Dict = {},
        draft_reasoning: Dict = {},
        vendor_draft_data: Dict = {}
    ) -> str:
        """
        Generate natural language explanation for inventory/draft questions.
        
        This method combines product context, draft reasoning, and vendor info
        to answer user questions about inventory risk and reorder quantities.
        
        Args:
            user_question: User's question
            product_data: Product information (stock, risk, sales)
            draft_reasoning: AI reasoning from reorder calculation
            vendor_draft_data: Vendor draft summary
            
        Returns:
            Natural language explanation
        """
        # Build context for AI
        context_parts = []
        
        if product_data:
            context_parts.append(f"Product: {product_data.get('title', 'Unknown')}")
            context_parts.append(f"Current stock: {product_data.get('current_stock', 0)} units")
            
            daily_sales = product_data.get('daily_sales') or product_data.get('daily_avg', 0)
            context_parts.append(f"Daily sales: {daily_sales:.1f} units/day")
            context_parts.append(f"Risk level: {product_data.get('risk_level', 'Unknown')}")
            
            if product_data.get('days_left'):
                context_parts.append(f"Days until stockout: {product_data.get('days_left'):.1f} days")
        
        if draft_reasoning:
            context_parts.append("\nDraft Calculation:")
            context_parts.append(f"- Base sales: {draft_reasoning.get('base_sales', 0):.1f}/day")
            context_parts.append(f"- Trend factor: {draft_reasoning.get('trend_factor', 1.0):.2f}x ({draft_reasoning.get('trend_explanation', 'No trend data')})")
            context_parts.append(f"- Seasonal factor: {draft_reasoning.get('seasonal_factor', 1.0):.2f}x ({draft_reasoning.get('seasonal_explanation', 'No seasonal data')})")
            context_parts.append(f"- Safety stock: {draft_reasoning.get('safety_stock', 0):.0f} units ({draft_reasoning.get('safety_explanation', 'No safety data')})")
            context_parts.append(f"- Coverage days: {draft_reasoning.get('coverage_days', 30)}")
            
            final_qty = draft_reasoning.get('final_quantity') or draft_reasoning.get('suggested_qty', 0)
            context_parts.append(f"- Suggested quantity: {final_qty} units")
            
            if draft_reasoning.get('calculation_breakdown'):
                context_parts.append(f"- Formula: {draft_reasoning.get('calculation_breakdown')}")
        
        if vendor_draft_data:
            context_parts.append(f"\nVendor: {vendor_draft_data.get('vendor_name', 'Unknown')}")
            context_parts.append(f"Total products in draft: {vendor_draft_data.get('total_products', 0)}")
            context_parts.append(f"Total quantity: {vendor_draft_data.get('total_quantity', 0)}")
            
            if vendor_draft_data.get('estimated_cost'):
                context_parts.append(f"Estimated cost: ${vendor_draft_data.get('estimated_cost', 0):.2f}")
            
            if vendor_draft_data.get('lead_time_days'):
                context_parts.append(f"Lead time: {vendor_draft_data.get('lead_time_days')} days")
        
        context = "\n".join(context_parts)
        
        prompt = f"""You are an inventory assistant helping a user understand their inventory decisions.

Context:
{context}

User's question: "{user_question}"

Provide a clear, concise answer that:
1. Directly answers their question
2. References specific numbers from the context
3. Explains the reasoning behind calculations
4. Is friendly and conversational
5. Is under 150 words

Answer:"""

        try:
            response = await self.chat_completion(
                prompt=prompt,
                temperature=0.7,
                max_tokens=400
            )
            return response.strip()
            
        except Exception as e:
            print(f"❌ Error generating explanation: {e}")
            
            # Fallback response
            if draft_reasoning:
                final_qty = draft_reasoning.get('final_quantity') or draft_reasoning.get('suggested_qty', 0)
                base_sales = draft_reasoning.get('base_sales', 0)
                coverage = draft_reasoning.get('coverage_days', 30)
                current_stock = product_data.get('current_stock', 0)
                
                return (f"Based on your recent sales of {base_sales:.1f} units per day and "
                       f"current stock of {current_stock} units, I suggested {final_qty} units "
                       f"to maintain {coverage} days of coverage. This includes safety stock to "
                       f"account for demand variability. You can adjust this quantity if needed.")
            else:
                return (f"I understand you're asking about {user_question}. Based on the available data, "
                       f"this calculation factors in your sales trends, seasonality, and safety stock "
                       f"requirements. If you'd like more specific details, please let me know what "
                       f"aspect you'd like me to explain further.")
    
    async def explain_draft_reasoning(
        self,
        user_question: str,
        draft_reasoning: Dict,
        product_data: Dict
    ) -> str:
        """
        DEPRECATED: Use explain_inventory_reasoning instead.
        Kept for backward compatibility.
        """
        return await self.explain_inventory_reasoning(
            user_question=user_question,
            product_data=product_data,
            draft_reasoning=draft_reasoning
        )