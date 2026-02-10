import psycopg2
from app.config import settings

# Connect to database
conn = psycopg2.connect(settings.DATABASE_URL)
cursor = conn.cursor()

try:
    # Drop old constraint
    cursor.execute("ALTER TABLE sales_history DROP CONSTRAINT IF EXISTS uix_product_date;")
    print("✓ Dropped old constraint")
    
    # Add new constraint
    cursor.execute("""
        ALTER TABLE sales_history 
        ADD CONSTRAINT uix_product_date_order 
        UNIQUE (product_id, date, shopify_order_id);
    """)
    print("✓ Added new constraint")
    
    conn.commit()
    print("✅ Constraint updated successfully!")
    
except Exception as e:
    print(f"❌ Error: {e}")
    conn.rollback()
finally:
    cursor.close()
    conn.close()