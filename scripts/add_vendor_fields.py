"""
Add vendor-related fields to products table.
Run this ONCE before using the new sync.
"""

from sqlalchemy import text
from app.db.session import engine

def migrate():
    """Add new columns to products table."""
    
    print("🔄 Adding vendor-related fields to products table...")
    
    with engine.begin() as conn:
        # Add vendor_id column
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD COLUMN IF NOT EXISTS vendor_id UUID
            """))
            print("✅ Added vendor_id column")
        except Exception as e:
            print(f"⚠️  vendor_id: {e}")
        
        # Add foreign key constraint
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD CONSTRAINT fk_products_vendor 
                FOREIGN KEY (vendor_id) REFERENCES vendors(id) ON DELETE SET NULL
            """))
            print("✅ Added vendor_id foreign key")
        except Exception as e:
            print(f"⚠️  FK constraint (might already exist): {e}")
        
        # Add unit_cost column
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD COLUMN IF NOT EXISTS unit_cost NUMERIC(10, 2)
            """))
            print("✅ Added unit_cost column")
        except Exception as e:
            print(f"⚠️  unit_cost: {e}")
        
        # Add daily_avg column
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD COLUMN IF NOT EXISTS daily_avg NUMERIC(10, 2)
            """))
            print("✅ Added daily_avg column")
        except Exception as e:
            print(f"⚠️  daily_avg: {e}")
        
        # Add trend_factor column
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD COLUMN IF NOT EXISTS trend_factor NUMERIC(10, 2)
            """))
            print("✅ Added trend_factor column")
        except Exception as e:
            print(f"⚠️  trend_factor: {e}")
        
        # Add volatility column
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD COLUMN IF NOT EXISTS volatility NUMERIC(10, 2)
            """))
            print("✅ Added volatility column")
        except Exception as e:
            print(f"⚠️  volatility: {e}")
        
        # Add seasonal_factor column
        try:
            conn.execute(text("""
                ALTER TABLE products 
                ADD COLUMN IF NOT EXISTS seasonal_factor NUMERIC(10, 2) DEFAULT 1.0
            """))
            print("✅ Added seasonal_factor column")
        except Exception as e:
            print(f"⚠️  seasonal_factor: {e}")
        
        # Add indexes
        try:
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS ix_products_vendor_id ON products(vendor_id)
            """))
            print("✅ Added index on vendor_id")
        except Exception as e:
            print(f"⚠️  index: {e}")
    
    print("\n🎉 Migration complete!")

if __name__ == "__main__":
    migrate()