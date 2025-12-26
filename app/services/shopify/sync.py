"""
Shopify Sync Service.
Orchestrates the full sync process: products → AI classification → database.

This is the CORE of your product - it brings everything together.
"""

from sqlalchemy.orm import Session
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional
from app.services.shopify.client import ShopifyClient
from app.services.ai.client import AIClient
from app.services.calculation.risk import RiskCalculator
from app.db.models.product import Product
from app.db.models.sales_history import SalesHistory
from app.db.models.store import Store
from app.db.models.vendor import Vendor
import random


class ShopifySync:
    """
    Main sync orchestrator.
    
    Workflow:
    1. Fetch products from Shopify
    2. Classify with AI (category, seasonality)
    3. Generate sales history (mock data for now)
    4. Calculate risk levels
    5. Save everything to database
    """
    
    def __init__(
        self,
        db: Session,
        store_id: str,
        shop_domain: str,
        access_token: str
    ):
        """
        Initialize sync service.
        
        Args:
            db: Database session
            store_id: Store UUID
            shop_domain: Shopify store domain
            access_token: Shopify access token
        """
        self.db = db
        self.store_id = store_id
        self.shopify_client = ShopifyClient(shop_domain, access_token)
        self.ai_client = AIClient()
        
        print(f"🔄 ShopifySync initialized for store {store_id}")
    
    async def sync_all(self, use_mock_sales: bool = True) -> Dict:
        """
        Execute full sync process.
        
        This is the main entry point - runs all sync steps.
        
        Args:
            use_mock_sales: If True, generate mock sales data (use until Shopify approves order access)
            
        Returns:
            Sync summary with counts
        """
        print(f"\n{'='*60}")
        print(f"🚀 STARTING FULL SYNC")
        print(f"{'='*60}\n")
        
        start_time = datetime.now()
        
        try:
            # Step 1: Sync products from Shopify
            print(f"📦 Step 1: Fetching products from Shopify...")
            products_synced = await self.sync_products()
            
            # Step 2: Generate/sync sales history
            if use_mock_sales:
                print(f"\n📊 Step 2: Generating mock sales data...")
                sales_records = await self.generate_mock_sales_history()
            else:
                print(f"\n📊 Step 2: Fetching real orders from Shopify...")
                sales_records = await self.sync_orders()
            
            # Step 3: Calculate risk for all products
            print(f"\n⚠️  Step 3: Calculating risk levels...")
            products_analyzed = await self.calculate_all_risks()
            
            # Step 4: Update store sync timestamp
            store = self.db.query(Store).filter(Store.id == self.store_id).first()
            if store:
                store.last_sync_at = datetime.utcnow()
                self.db.commit()
            
            duration = (datetime.now() - start_time).total_seconds()
            
            print(f"\n{'='*60}")
            print(f"✅ SYNC COMPLETED SUCCESSFULLY")
            print(f"{'='*60}")
            print(f"   Duration: {duration:.1f}s")
            print(f"   Products synced: {products_synced}")
            print(f"   Sales records: {sales_records}")
            print(f"   Products analyzed: {products_analyzed}")
            print(f"{'='*60}\n")
            
            return {
                "success": True,
                "duration_seconds": duration,
                "products_synced": products_synced,
                "sales_records_created": sales_records,
                "products_analyzed": products_analyzed,
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            print(f"\n❌ SYNC FAILED: {e}")
            raise
    
    async def sync_products(self) -> int:
        """
        Sync products from Shopify to database.
        
        For each product:
        1. Fetch from Shopify
        2. Classify with AI
        3. Save/update in database
        
        Returns:
            Number of products synced
        """
        # Fetch all products from Shopify
        shopify_products = await self.shopify_client.get_all_products()
        
        print(f"   Found {len(shopify_products)} products in Shopify")
        
        products_synced = 0
        
        for sp in shopify_products:
            try:
                # Extract basic info
                product_id = str(sp.get("id"))
                title = sp.get("title")
                vendor = sp.get("vendor", "Unknown")
                
                # Get first variant (simplified - in production, handle multiple variants)
                variants = sp.get("variants", [])
                if not variants:
                    print(f"   ⚠️  Skipping {title} - no variants")
                    continue
                
                first_variant = variants[0]
                sku = first_variant.get("sku")
                variant_id = str(first_variant.get("id"))
                current_stock = first_variant.get("inventory_quantity", 0)
                
                # Check if product already exists
                existing_product = self.db.query(Product).filter(
                    Product.store_id == self.store_id,
                    Product.shopify_product_id == product_id,
                    Product.shopify_variant_id == variant_id
                ).first()
                
                if existing_product:
                    # Update existing product
                    existing_product.title = title
                    existing_product.vendor = vendor
                    existing_product.sku = sku
                    existing_product.current_stock = current_stock
                    existing_product.updated_at = datetime.utcnow()
                    
                    product = existing_product
                    action = "updated"
                else:
                    # Create new product
                    product = Product(
                        store_id=self.store_id,
                        shopify_product_id=product_id,
                        shopify_variant_id=variant_id,
                        sku=sku,
                        title=title,
                        vendor=vendor,
                        current_stock=current_stock
                    )
                    self.db.add(product)
                    action = "created"
                
                # AI Classification (only if not already classified)
                if not product.ai_classification:
                    print(f"   🤖 Classifying: {title[:40]}...")
                    
                    classification = await self.ai_client.classify_product(
                        title=title,
                        description=sp.get("body_html", ""),
                        tags=sp.get("tags", "").split(",") if sp.get("tags") else []
                    )
                    
                    product.ai_classification = classification
                    
                    print(f"      → {classification['category']} | {classification['seasonality']}")
                
                # Commit after each product
                self.db.commit()
                self.db.refresh(product)
                
                products_synced += 1
                
                if products_synced % 10 == 0:
                    print(f"   Progress: {products_synced}/{len(shopify_products)} products...")
                
            except Exception as e:
                print(f"   ❌ Error syncing product {sp.get('title')}: {e}")
                self.db.rollback()
                continue
        
        print(f"   ✅ Synced {products_synced} products")
        return products_synced
    
    async def generate_mock_sales_history(self) -> int:
        """
        Generate mock sales data for testing.
        
        Use this until Shopify approves order access!
        
        For each product:
        1. Generate realistic daily sales (last 30 days)
        2. Save to sales_history table
        3. Update product.sales_data
        
        Returns:
            Number of sales records created
        """
        products = self.db.query(Product).filter(
            Product.store_id == self.store_id
        ).all()
        
        print(f"   Generating mock sales for {len(products)} products...")
        
        total_records = 0
        
        for product in products:
            # Determine average daily sales based on product type
            title_lower = product.title.lower()
            
            if any(word in title_lower for word in ["jacket", "coat", "winter", "sweater"]):
                avg_sales = random.uniform(3, 8)  # Seasonal apparel
                volatility = 0.4
            elif any(word in title_lower for word in ["phone", "case", "electronics", "charger"]):
                avg_sales = random.uniform(5, 12)  # Popular accessories
                volatility = 0.3
            elif any(word in title_lower for word in ["christmas", "holiday", "ornament", "decoration"]):
                avg_sales = random.uniform(10, 20)  # Seasonal decorations
                volatility = 0.5
            else:
                avg_sales = random.uniform(2, 6)  # Generic product
                volatility = 0.35
            
            # Generate 30 days of sales
            sales_history_list = []
            
            for i in range(30):
                sale_date = date.today() - timedelta(days=30-i)
                
                # Add randomness
                variation = random.uniform(-avg_sales * volatility, avg_sales * volatility)
                quantity = max(0, int(avg_sales + variation))
                
                # Add occasional spikes (10% chance)
                if random.random() < 0.1:
                    quantity = int(quantity * random.uniform(2, 3))
                
                # Check if record exists
                existing = self.db.query(SalesHistory).filter(
                    SalesHistory.product_id == product.id,
                    SalesHistory.date == sale_date
                ).first()
                
                if not existing:
                    sales_record = SalesHistory(
                        store_id=self.store_id,
                        product_id=product.id,
                        date=sale_date,
                        quantity_sold=quantity,
                        is_promotional=quantity > avg_sales * 2  # Flag spikes
                    )
                    self.db.add(sales_record)
                    total_records += 1
                
                sales_history_list.append(quantity)
            
            # Update product.sales_data
            daily_avg = sum(sales_history_list) / len(sales_history_list)
            last_7_avg = sum(sales_history_list[-7:]) / 7 if len(sales_history_list) >= 7 else daily_avg
            
            # Calculate volatility (coefficient of variation)
            import statistics
            stdev = statistics.stdev(sales_history_list) if len(sales_history_list) > 1 else 0
            volatility_calc = stdev / daily_avg if daily_avg > 0 else 0
            
            product.sales_data = {
                "last_30_days": sales_history_list,
                "daily_avg": round(daily_avg, 2),
                "last_7_avg": round(last_7_avg, 2),
                "volatility": round(volatility_calc, 2)
            }
            
            if total_records % 100 == 0 and total_records > 0:
                print(f"      Generated {total_records} sales records...")
        
        self.db.commit()
        
        print(f"   ✅ Generated {total_records} mock sales records")
        return total_records
    
    async def sync_orders(self) -> int:
        """
        Sync real orders from Shopify (when customer data access is approved).
        
        THIS WON'T WORK YET - Need Shopify approval!
        
        Returns:
            Number of sales records created
        """
        print(f"   ⚠️  Real order sync not available yet")
        print(f"   → Need Shopify customer data access approval")
        print(f"   → Using mock data for now")
        
        return 0
    
    async def calculate_all_risks(self) -> int:
        """
        Calculate risk levels for all products.
        
        For each product:
        1. Get sales history
        2. Use RiskCalculator
        3. Update product risk fields
        
        Returns:
            Number of products analyzed
        """
        products = self.db.query(Product).filter(
            Product.store_id == self.store_id
        ).all()
        
        print(f"   Analyzing risk for {len(products)} products...")
        
        analyzed_count = 0
        high_risk_count = 0
        medium_risk_count = 0
        safe_count = 0
        
        for product in products:
            # Get sales history
            sales_records = self.db.query(SalesHistory).filter(
                SalesHistory.product_id == product.id
            ).order_by(SalesHistory.date.asc()).all()
            
            if not sales_records:
                # No sales data - mark as low confidence
                product.risk_level = "Safe"
                product.low_confidence = True
                product.days_left = float('inf')
                continue
            
            # Extract quantities
            sales_history = [r.quantity_sold for r in sales_records]
            
            # Calculate risk
            calculator = RiskCalculator(
                current_stock=product.current_stock,
                sales_history=sales_history
            )
            
            analysis = calculator.get_complete_analysis()
            
            # Update product
            product.days_left = analysis['days_left']
            product.risk_level = analysis['risk_level']
            product.low_confidence = analysis['low_confidence']
            product.last_calculated_at = datetime.utcnow()
            
            # Update sales_data if not already set
            if not product.sales_data:
                product.sales_data = {
                    "last_30_days": sales_history,
                    "daily_avg": analysis['daily_avg'],
                    "volatility": analysis['volatility']
                }
            
            analyzed_count += 1
            
            # Count by risk level
            if analysis['risk_level'] == 'High':
                high_risk_count += 1
            elif analysis['risk_level'] == 'Medium':
                medium_risk_count += 1
            else:
                safe_count += 1
            
            if analyzed_count % 20 == 0:
                print(f"      Progress: {analyzed_count}/{len(products)} products...")
        
        self.db.commit()
        
        print(f"   ✅ Risk analysis complete:")
        print(f"      🔴 High risk: {high_risk_count}")
        print(f"      🟡 Medium risk: {medium_risk_count}")
        print(f"      🟢 Safe: {safe_count}")
        
        return analyzed_count
    
    async def sync_store_location(self) -> Dict:
        """
        Get and save store location info (for hemisphere detection).
        
        Returns:
            Store location dict
        """
        shop_info = await self.shopify_client.get_shop_info()
        
        location = {
            "country": shop_info.get("country_name", "US"),
            "country_code": shop_info.get("country_code", "US"),
            "city": shop_info.get("city", ""),
            "timezone": shop_info.get("iana_timezone", "America/New_York"),
            "hemisphere": "Northern"  # Default
        }
        
        # Detect hemisphere based on country
        southern_countries = ["AU", "NZ", "ZA", "AR", "CL", "BR"]
        if shop_info.get("country_code") in southern_countries:
            location["hemisphere"] = "Southern"
        
        # Update store
        store = self.db.query(Store).filter(Store.id == self.store_id).first()
        if store:
            store.store_location = location
            self.db.commit()
            
            print(f"   ✅ Store location: {location['country']} ({location['hemisphere']} hemisphere)")
        
        return location