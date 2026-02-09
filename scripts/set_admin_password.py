"""
Set password for the default admin user.
Run this after migration to set a real password.
"""

from app.db.session import SessionLocal
from app.db.models.user import User
from app.services.auth.password import hash_password

def set_admin_password():
    email = "tragicleo1010@gmail.com"
    new_password = input(f"Enter new password for {email}: ")
    
    if len(new_password) < 8:
        print("❌ Password must be at least 8 characters")
        return
    
    db = SessionLocal()
    
    try:
        user = db.query(User).filter(User.email == email).first()
        
        if not user:
            print(f"❌ User {email} not found")
            return
        
        # Hash and update password
        user.password_hash = hash_password(new_password)
        db.commit()
        
        print(f"\n✅ Password updated for {email}")
        print(f"\nYou can now login with:")
        print(f"  Email: {email}")
        print(f"  Password: {new_password}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    print("="*60)
    print("🔧 SET ADMIN PASSWORD")
    print("="*60)
    print()
    set_admin_password()