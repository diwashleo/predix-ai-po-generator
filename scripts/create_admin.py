"""
Script to create the first admin user.
Run this once to bootstrap the admin system.
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.session import SessionLocal
from app.db.models.admin import Admin, AdminRole
from app.services.auth.password import hash_password

def create_first_admin():
    """Create the first super admin."""
    db = SessionLocal()
    
    try:
        # Check if any admin exists
        existing = db.query(Admin).first()
        if existing:
            print("❌ Admin user already exists!")
            print(f"   Email: {existing.email}")
            return
        
        # Get details
        email = input("Admin email: ").strip()
        full_name = input("Full name: ").strip()
        password = input("Password: ").strip()
        
        if not email or not full_name or not password:
            print("❌ All fields required!")
            return
        
        # Create admin
        admin = Admin(
            email=email,
            full_name=full_name,
            hashed_password=hash_password(password),
            role=AdminRole.SUPER_ADMIN,
            is_active=True
        )
        
        db.add(admin)
        db.commit()
        
        print(f"\n✅ Super admin created successfully!")
        print(f"   Email: {email}")
        print(f"   Role: SUPER_ADMIN")
        print(f"\nYou can now login at POST /api/v1/admin/auth/login")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_first_admin()