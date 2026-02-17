"""
app/services/shopify/sync.py
Shopify Sync Service.
Orchestrates the full sync process: products → AI classification → database.

UPDATED: Uses GraphQL client (unitCost fetched inline with products).
No more separate get_inventory_item() calls per product.
"""

from sqlalchemy.orm import Session
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional
from app.services.shopify.client import ShopifyClient
from app.services.ai.client import AIClient
from app.services.calculation.risk import RiskCalculator
from app.services.auto_draft_service import AutoDraftService
from app.db.models.product import Product
from app.db.models.sales_history import SalesHistory
from app.db.models.store import Store
from app.db.models.vendor import Vendor
import traceback
import statistics
from app.services.encryption import encryption_service

class ShopifySync:
    """
    Main sync orchestrator.
    
    Workflow:
    1. Fetch products from Shopify (GraphQL - includes unitCost inline)
    2. Classify with AI (category, seasonality)
    3. Calculate seasonal factors
    4. Fetch real orders and create sales history
    5. Calculate risk levels
    6. Auto-generate vendor drafts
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
            access_token: Shopify access token (encrypted)
        """
        self.db = db
        self.store_id = store_id

        # SECURITY FIX: DECRYPT TOKEN BEFORE USE
        try:
            decrypted_token = encryption_service.decrypt(access_token)
            print(f"🔓 Access token decrypted successfully")
        except Exception as e:
            print(f"❌ Failed to decrypt access token: {e}")
            raise ValueError(
                "Failed to decrypt access token. "
                "The encryption key may have changed or the token is corrupted."
            )
            
        self.shopify_client = ShopifyClient(shop_domain, decrypted_token)
        self.ai_client = AIClient()
        
        print(f"🔄 ShopifySync initialized for store {store_id}")
    
    async def sync_all(self) -> Dict:
        """
        Execute full sync process.
        
        This is the main entry point - runs all sync steps.
        
        Returns:
            Sync summary with counts
        """
        print(f"\n{'='*60}")
        print(f"🚀 STARTING FULL SYNC (GraphQL)")
        print(f"{'='*60}\n")
        
        start_time = datetime.now()
        
        try:
            # Step 1: Sync store location (for hemisphere)
            print(f"📍 Step 1: Syncing store location...")
            await self.sync_store_location()
            
            # Step 2: Sync products from Shopify
            print(f"\n📦 Step 2: Fetching products from Shopify...")
            products_synced = await self.sync_products()
            
            # Step 3: Fetch real orders from Shopify
            print(f"\n📊 Step 3: Fetching real orders from Shopify...")
            sales_records = await self.sync_orders()
            
            # Step 4: Calculate risk for all products
            print(f"\n⚠️  Step 4: Calculating risk levels...")
            products_analyzed = await self.calculate_all_risks()
            
            # Step 5: AUTO-GENERATE VENDOR DRAFTS
            print(f"\n📋 Step 5: Auto-generating vendor drafts...")
            draft_service = AutoDraftService(self.db)
            draft_service.generate_vendor_drafts(self.store_id)
            
            # Step 6: Update store sync timestamp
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
            traceback.print_exc()
            raise
    
    async def sync_products(self) -> int:
        """
        Sync products from Shopify to database.
        
        For each product:
        1. Fetch from Shopify (GraphQL - includes unitCost inline!)
        2. Extract pricing (selling_price, unit_cost, currency)
        3. Create/link vendor
        4. Classify with AI
        5. Calculate seasonal factor
        6. Save/update in database
        
        UPDATED: unitCost now comes inline with product variants from GraphQL.
        No more separate get_inventory_item() calls per product!
        
        Returns:
            Number of products synced
        """
        # Get store for location info
        store = self.db.query(Store).filter(Store.id == self.store_id).first()
        store_location = store.store_location or {"hemisphere": "Northern"}
        
        # Fetch all products from Shopify (GraphQL handles pagination)
        shopify_products = await self.shopify_client.get_all_products()
        
        print(f"   Found {len(shopify_products)} products in Shopify")
        
        products_synced = 0
        
        for sp in shopify_products:
            try:
                # Extract basic info
                product_id = str(sp.get("id"))
                title = sp.get("title")
                vendor_name = sp.get("vendor", "Unknown")
                
                # Get currency
                currency = sp.get("currency", "USD")
                if not currency:
                    currency = "USD"
                
                # Get first variant
                variants = sp.get("variants", [])
                if not variants:
                    print(f"   ⚠️  Skipping {title} - no variants")
                    continue
                
                first_variant = variants[0]
                sku = first_variant.get("sku")
                variant_id = str(first_variant.get("id"))
                current_stock = first_variant.get("inventory_quantity", 0)
                
                # Extract selling price
                selling_price = None
                if first_variant.get("price"):
                    try:
                        selling_price = float(first_variant.get("price"))
                    except (ValueError, TypeError):
                        print(f"   ⚠️  Invalid price for {title}")
                
                # =================================================
                # GRAPHQL OPTIMIZATION: unitCost is now inline!
                # No more separate get_inventory_item() call needed.
                # =================================================
                unit_cost = None
                if first_variant.get("_unit_cost"):
                    try:
                        unit_cost = float(first_variant.get("_unit_cost"))
                    except (ValueError, TypeError):
                        pass
                
                # Get or create vendor
                vendor = self.db.query(Vendor).filter(
                    Vendor.store_id == self.store_id,
                    Vendor.name == vendor_name
                ).first()
                
                if not vendor:
                    vendor = Vendor(
                        store_id=self.store_id,
                        name=vendor_name
                    )
                    self.db.add(vendor)
                    self.db.flush()  # Get vendor.id
                
                # Check if product exists
                existing_product = self.db.query(Product).filter(
                    Product.store_id == self.store_id,
                    Product.shopify_product_id == product_id,
                    Product.shopify_variant_id == variant_id
                ).first()
                
                if existing_product:
                    # Update existing
                    existing_product.title = title
                    existing_product.vendor_id = vendor.id
                    existing_product.sku = sku
                    existing_product.current_stock = current_stock
                    existing_product.selling_price = selling_price
                    # Keep existing cost if new one is None
                    existing_product.unit_cost = unit_cost if unit_cost is not None else existing_product.unit_cost
                    existing_product.currency = currency
                    existing_product.updated_at = datetime.utcnow()
                    
                    product = existing_product
                    
                    # Show pricing info in logs
                    price_info = f"${selling_price:.2f}" if selling_price else "N/A"
                    cost_info = f"${unit_cost:.2f}" if unit_cost else (f"${existing_product.unit_cost:.2f}" if existing_product.unit_cost else "N/A")
                    if products_synced < 5:  # Show first 5 for verification
                        print(f"   ✓ Updated: {title[:40]} (Stock: {current_stock}, Price: {price_info}, Cost: {cost_info})")
                else:
                    # Create new
                    product = Product(
                        store_id=self.store_id,
                        shopify_product_id=product_id,
                        shopify_variant_id=variant_id,
                        sku=sku,
                        title=title,
                        vendor_id=vendor.id,
                        current_stock=current_stock,
                        selling_price=selling_price,
                        unit_cost=unit_cost,
                        currency=currency
                    )
                    self.db.add(product)
                    
                    # Show pricing info in logs
                    price_info = f"${selling_price:.2f}" if selling_price else "N/A"
                    cost_info = f"${unit_cost:.2f}" if unit_cost else "N/A"
                    if products_synced < 5:  # Show first 5 for verification
                        print(f"   + Created: {title[:40]} (Stock: {current_stock}, Price: {price_info}, Cost: {cost_info})")
                
                # AI Classification (only if not classified)
                if not product.ai_classification:
                    if products_synced < 3:  # Only log first 3
                        print(f"   🤖 Classifying: {title[:40]}...")
                    
                    classification = await self.ai_client.classify_product(
                        title=title,
                        description=sp.get("body_html", ""),
                        tags=sp.get("tags", "").split(",") if sp.get("tags") else []
                    )
                    
                    product.ai_classification = classification
                    if products_synced < 3:
                        print(f"      → {classification['category']} | {classification['seasonality']}")
                
                # Calculate seasonal factor
                if product.ai_classification:
                    current_month = datetime.now().month
                    seasonal_result = await self.ai_client.get_seasonal_multiplier(
                        product_classification=product.ai_classification,
                        current_month=current_month,
                        store_location=store_location
                    )
                    product.seasonal_factor = seasonal_result['multiplier']
                
                # Commit after each product
                self.db.commit()
                self.db.refresh(product)
                
                products_synced += 1
                
                if products_synced % 10 == 0:
                    print(f"   Progress: {products_synced}/{len(shopify_products)} products...")
                
            except Exception as e:
                print(f"   ❌ Error syncing product {sp.get('title')}: {e}")
                traceback.print_exc()
                self.db.rollback()
                continue
        
        print(f"   ✅ Synced {products_synced} products")
        return products_synced
    
    async def sync_orders(self) -> int:
        """
        Fetch real orders from Shopify and create sales history WITH PRICING.
        
        Fetches orders from last 30 days and extracts sales data with revenue/cost.
        
        Returns:
            Number of sales records created
        """
        try:
            # Get orders from last 30 days
            thirty_days_ago = datetime.utcnow() - timedelta(days=30)
            thirty_days_ago_str = thirty_days_ago.strftime('%Y-%m-%dT%H:%M:%S-00:00')
            
            print(f"   📅 Fetching orders since: {thirty_days_ago.strftime('%Y-%m-%d')}")
            
            # Fetch orders from Shopify (GraphQL handles pagination internally)
            orders = await self.shopify_client.get_orders(
                created_at_min=thirty_days_ago_str,
                status='any',
                limit=250
            )
            
            if not orders:
                print(f"   ℹ️  No orders found in last 30 days")
                print(f"   💡 This is normal for new/test stores")
                return 0
            
            print(f"   📦 Found {len(orders)} orders")
            
            # Get all products for this store
            products = self.db.query(Product).filter(
                Product.store_id == self.store_id
            ).all()
            
            # Create product lookup by Shopify product ID
            product_map = {p.shopify_product_id: p for p in products}
            
            sales_created = 0
            sales_updated = 0
            sales_by_product = {}  # Track sales per product for analytics
            processed_sales = set()  # Track (product_id, date, order_id) tuples
            
            for order in orders:
                try:
                    # Parse order date and currency
                    order_date_str = order.get('created_at', '')
                    order_date = datetime.fromisoformat(order_date_str.replace('Z', '+00:00')).date()
                    order_currency = order.get('currency', 'USD')
                    order_id = str(order.get('id'))
                    
                    # Process each line item (product) in the order
                    for line_item in order.get('line_items', []):
                        product_id = str(line_item.get('product_id'))
                        quantity = line_item.get('quantity', 1)
                        
                        # Extract pricing from order
                        selling_price = None
                        if line_item.get('price'):
                            try:
                                selling_price = float(line_item.get('price'))
                            except (ValueError, TypeError):
                                print(f"   ⚠️  Invalid price in order {order_id}")
                        
                        # Find matching product in our database
                        product = product_map.get(product_id)
                        
                        if not product:
                            continue  # Skip products not in our system

                        # Create a unique key for this sale
                        sale_key = (str(product.id), order_date, order_id)

                        # Skip if we've already processed this in THIS sync
                        if sale_key in processed_sales:
                            continue

                        # Mark as processed
                        processed_sales.add(sale_key)

                        # Check if this sale already exists (avoid duplicates)
                        existing_sale = self.db.query(SalesHistory).filter(
                            SalesHistory.product_id == product.id,
                            SalesHistory.date == order_date,
                            SalesHistory.shopify_order_id == order_id
                        ).first()
                        
                        if existing_sale:
                            # Update existing record
                            existing_sale.quantity_sold = quantity
                            existing_sale.selling_price = selling_price
                            existing_sale.unit_cost = float(product.unit_cost) if product.unit_cost else None
                            
                            # Recalculate totals
                            if selling_price:
                                existing_sale.total_revenue = quantity * selling_price
                            
                            if existing_sale.unit_cost:
                                existing_sale.total_cost = quantity * existing_sale.unit_cost
                            
                            existing_sale.currency = order_currency
                            sales_updated += 1
                            
                        else:
                            # Calculate revenue and cost
                            unit_cost = float(product.unit_cost) if product.unit_cost else None
                            
                            total_revenue = None
                            if selling_price:
                                total_revenue = quantity * selling_price
                            
                            total_cost = None
                            if unit_cost:
                                total_cost = quantity * unit_cost
                            
                            # Create new sales record WITH PRICING
                            sale = SalesHistory(
                                store_id=self.store_id,
                                product_id=product.id,
                                date=order_date,
                                quantity_sold=quantity,
                                selling_price=selling_price,
                                unit_cost=unit_cost,
                                total_revenue=total_revenue,
                                total_cost=total_cost,
                                currency=order_currency,
                                shopify_order_id=order_id,
                                is_promotional=False
                            )
                            self.db.add(sale)
                            sales_created += 1
                        
                        # Track for analytics
                        if product.id not in sales_by_product:
                            sales_by_product[product.id] = []
                        sales_by_product[product.id].append(quantity)
                    
                except Exception as e:
                    print(f"   ⚠️  Error processing order {order.get('id')}: {e}")
                    continue
            
            # Commit all sales records
            self.db.commit()
            
            # Update product.sales_data for each product with sales
            for product_id, quantities in sales_by_product.items():
                product = self.db.query(Product).filter(Product.id == product_id).first()
                if product:
                    # Get full 30-day history
                    sales_records = self.db.query(SalesHistory).filter(
                        SalesHistory.product_id == product_id
                    ).order_by(SalesHistory.date.asc()).all()
                    
                    sales_history = [r.quantity_sold for r in sales_records]
                    
                    if sales_history:
                        daily_avg = sum(sales_history) / len(sales_history)
                        last_7 = sales_history[-7:] if len(sales_history) >= 7 else sales_history
                        last_7_avg = sum(last_7) / len(last_7)
                        
                        stdev = statistics.stdev(sales_history) if len(sales_history) > 1 else 0
                        volatility = stdev / daily_avg if daily_avg > 0 else 0
                        
                        product.sales_data = {
                            "last_30_days": sales_history,
                            "daily_avg": round(daily_avg, 2),
                            "last_7_avg": round(last_7_avg, 2),
                            "volatility": round(volatility, 2)
                        }
            
            self.db.commit()
            
            print(f"   ✅ Created {sales_created} sales records, updated {sales_updated} existing records")
            print(f"   📊 Updated analytics for {len(sales_by_product)} products")
            
            return sales_created
            
        except Exception as e:
            print(f"   ❌ Error fetching orders: {e}")
            traceback.print_exc()
            print(f"   ⚠️  Continuing sync without sales data...")
            return 0
    
    async def calculate_all_risks(self) -> int:
        """
        Calculate risk levels for all products.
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
            sales_records = self.db.query(SalesHistory).filter(
                SalesHistory.product_id == product.id
            ).order_by(SalesHistory.date.asc()).all()
            
            if not sales_records:
                product.risk_level = "Safe"
                product.low_confidence = True
                product.days_left = 999
                product.daily_avg = 0.0
                product.trend_factor = 1.0
                product.volatility = 0.0
                continue
            
            sales_history = [r.quantity_sold for r in sales_records]
            
            calculator = RiskCalculator(
                current_stock=product.current_stock,
                sales_history=sales_history
            )
            
            analysis = calculator.get_complete_analysis()
            
            # Update product
            product.days_left = analysis['days_left']
            product.risk_level = analysis['risk_level']
            product.low_confidence = analysis['low_confidence']
            product.daily_avg = analysis['daily_avg']
            product.trend_factor = analysis['trend_factor']
            product.volatility = analysis['volatility']
            product.last_calculated_at = datetime.utcnow()
            
            if not product.sales_data:
                product.sales_data = {
                    "last_30_days": sales_history,
                    "daily_avg": analysis['daily_avg'],
                    "volatility": analysis['volatility']
                }
            
            analyzed_count += 1
            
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
        """
        shop_info = await self.shopify_client.get_shop_info()
        
        location = {
            "country": shop_info.get("country_name", "US"),
            "country_code": shop_info.get("country_code", "US"),
            "city": shop_info.get("city", ""),
            "timezone": shop_info.get("iana_timezone", "America/New_York"),
            "hemisphere": "Northern"
        }
        
        # Detect hemisphere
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