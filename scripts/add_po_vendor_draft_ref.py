# scripts/add_po_vendor_draft_ref.py

from sqlalchemy import text
from app.db.session import engine

def migrate():
    """Add vendor_draft_id to purchase_orders table."""
    
    print("🔄 Adding vendor_draft_id to purchase_orders...")
    
    with engine.begin() as conn:
        try:
            conn.execute(text("""
                ALTER TABLE purchase_orders 
                ADD COLUMN IF NOT EXISTS vendor_draft_id UUID
            """))
            print("✅ Added vendor_draft_id column")
        except Exception as e:
            print(f"⚠️  vendor_draft_id: {e}")
        
        try:
            conn.execute(text("""
                ALTER TABLE purchase_orders 
                ADD CONSTRAINT fk_po_vendor_draft 
                FOREIGN KEY (vendor_draft_id) REFERENCES vendor_drafts(id) ON DELETE SET NULL
            """))
            print("✅ Added vendor_draft_id foreign key")
        except Exception as e:
            print(f"⚠️  FK constraint (might already exist): {e}")
    
    print("\n🎉 Migration complete!")

if __name__ == "__main__":
    migrate()