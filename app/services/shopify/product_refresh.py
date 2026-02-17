"""
app/services/shopify/product_refresh.py
On-Demand Product Refresh.
Fetches fresh inventory data from Shopify before creating draft.

UPDATED: Uses GraphQL client. unitCost comes inline with product query.
No more separate get_inventory_item() call.
"""

from sqlalchemy.orm import Session
from datetime import datetime
from app.services.shopify.client import ShopifyClient, gid_to_numeric
from app.services.calculation.risk import RiskCalculator
from app.db.models.product import Product
from app.db.models.sales_history import SalesHistory
from app.db.models.store import Store
from app.services.encryption import encryption_service
from fastapi import HTTPException


class ProductRefresh:
    """
    Refresh a single product's inventory from Shopify.
    
    Use this before creating drafts to ensure data is current.
    """
    
    def __init__(self, db: Session, product_id: str):
        """
        Initialize product refresh.
        
        Args:
            db: Database session
            product_id: Product UUID to refresh
        """
        self.db = db
        self.product_id = product_id
    
    async def refresh(self) -> dict:
        """
        Refresh product inventory from Shopify.
        
        Steps:
        1. Get product from database
        2. Fetch fresh data from Shopify (GraphQL - includes unitCost inline)
        3. Update database
        4. Recalculate risk
        5. Return updated product data
        
        Returns:
            Dict with updated product info and metadata
        """
        print(f"\n🔄 Refreshing product {self.product_id}...")
        
        # Step 1: Get product from database
        product = self.db.query(Product).filter(Product.id == self.product_id).first()
        
        if not product:
            raise ValueError(f"Product {self.product_id} not found")
        
        old_stock = product.current_stock
        
        # Step 2: Get store credentials
        store = self.db.query(Store).filter(Store.id == product.store_id).first()
        
        if not store:
            raise ValueError(f"Store not found for product {self.product_id}")
        
        # SECURITY: Decrypt token before use
        try:
            decrypted_token = encryption_service.decrypt(store.shopify_access_token)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to decrypt access token: {str(e)}"
            )

        # Step 3: Fetch fresh data from Shopify (GraphQL)
        client = ShopifyClient(
            shop_domain=store.shopify_store_url,
            access_token=decrypted_token
        )
        
        shopify_product = await client.get_product_by_id(product.shopify_product_id)
        
        # Find the matching variant
        variants = shopify_product.get("variants", [])
        matching_variant = None
        
        for variant in variants:
            if str(variant.get("id")) == product.shopify_variant_id:
                matching_variant = variant
                break
        
        if not matching_variant:
            print(f"⚠️  Variant {product.shopify_variant_id} not found, using first variant")
            matching_variant = variants[0] if variants else {}
        
        # Step 4: Update inventory and pricing
        new_stock = matching_variant.get("inventory_quantity", 0)
        product.current_stock = new_stock
        product.updated_at = datetime.utcnow()
        
        # GRAPHQL BONUS: Update unitCost if available inline
        if matching_variant.get("_unit_cost"):
            try:
                product.unit_cost = float(matching_variant.get("_unit_cost"))
            except (ValueError, TypeError):
                pass
        
        # Update selling price if available
        if matching_variant.get("price"):
            try:
                product.selling_price = float(matching_variant.get("price"))
            except (ValueError, TypeError):
                pass
        
        stock_changed = old_stock != new_stock
        
        if stock_changed:
            print(f"   📊 Stock changed: {old_stock} → {new_stock} ({new_stock - old_stock:+d})")
        else:
            print(f"   ✓ Stock unchanged: {new_stock} units")
        
        # Step 5: Recalculate risk if stock changed
        if stock_changed:
            print(f"   🔄 Recalculating risk...")
            
            # Get sales history
            sales_records = self.db.query(SalesHistory).filter(
                SalesHistory.product_id == product.id
            ).order_by(SalesHistory.date.asc()).all()
            
            if sales_records:
                sales_history = [r.quantity_sold for r in sales_records]
                
                # Calculate risk
                calculator = RiskCalculator(
                    current_stock=new_stock,
                    sales_history=sales_history
                )
                
                analysis = calculator.get_complete_analysis()
                
                old_risk = product.risk_level
                
                # Update product
                product.days_left = analysis['days_left']
                product.risk_level = analysis['risk_level']
                product.low_confidence = analysis['low_confidence']
                product.last_calculated_at = datetime.utcnow()
                
                risk_changed = old_risk != analysis['risk_level']
                
                if risk_changed:
                    print(f"   ⚠️  Risk changed: {old_risk} → {analysis['risk_level']}")
                else:
                    print(f"   ✓ Risk unchanged: {analysis['risk_level']}")
        
        # Commit changes
        self.db.commit()
        self.db.refresh(product)
        
        print(f"✅ Product refreshed successfully\n")
        
        # Return summary
        return {
            "product_id": str(product.id),
            "title": product.title,
            "old_stock": old_stock,
            "new_stock": new_stock,
            "stock_changed": stock_changed,
            "current_risk": product.risk_level,
            "days_left": float(product.days_left) if product.days_left else None,
            "refreshed_at": datetime.utcnow().isoformat()
        }
    
    @staticmethod
    async def refresh_multiple(db: Session, product_ids: list) -> list:
        """
        Refresh multiple products at once.
        
        Useful when creating drafts for multiple products.
        
        Args:
            db: Database session
            product_ids: List of product UUIDs
            
        Returns:
            List of refresh results
        """
        print(f"\n🔄 Refreshing {len(product_ids)} products...")
        
        results = []
        
        for product_id in product_ids:
            try:
                refresher = ProductRefresh(db, product_id)
                result = await refresher.refresh()
                results.append(result)
            except Exception as e:
                print(f"❌ Failed to refresh {product_id}: {e}")
                results.append({
                    "product_id": product_id,
                    "error": str(e)
                })
        
        print(f"✅ Refreshed {len(results)} products\n")
        
        return results