import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.session import engine

# Drop the enum type
with engine.connect() as conn:
    conn.execute("DROP TYPE IF EXISTS adminrole CASCADE")
    conn.commit()
    print("✅ Dropped adminrole enum")