"""
Generate a Fernet encryption key for secure token storage.
Run this ONCE and save the key to your .env file.
"""

from cryptography.fernet import Fernet

# Generate a new key
key = Fernet.generate_key()

print("=" * 60)
print("🔑 YOUR ENCRYPTION KEY (save this to .env):")
print("=" * 60)
print(key.decode())
print("=" * 60)
print()
print("Add this to your .env file:")
print(f"ENCRYPTION_KEY={key.decode()}")
print()
print("⚠️  WARNING: Keep this key SECRET and NEVER commit it to git!")
print("⚠️  If you lose this key, you won't be able to decrypt existing tokens!")
print("=" * 60)