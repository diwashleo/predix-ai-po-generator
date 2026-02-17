"""
app/services/encryption.py
Encryption service for sensitive data.
Uses Fernet (symmetric encryption) for access tokens.
"""

from cryptography.fernet import Fernet
from app.config import settings


class EncryptionService:
    """
    Service for encrypting/decrypting sensitive data.
    
    Uses Fernet symmetric encryption (based on AES-128-CBC).
    """
    
    def __init__(self):
        """
        Initialize encryption service.
        
        Raises:
            ValueError: If ENCRYPTION_KEY is not set in config
        """
        if not settings.ENCRYPTION_KEY:
            raise ValueError(
                "ENCRYPTION_KEY is not set in environment. "
                "Run generate_encryption_key.py to generate one."
            )
        
        try:
            self.cipher = Fernet(settings.ENCRYPTION_KEY.encode())
        except Exception as e:
            raise ValueError(
                f"Invalid ENCRYPTION_KEY format: {e}. "
                "Make sure you copied the full key from generate_encryption_key.py"
            )
    
    def encrypt(self, plain_text: str) -> str:
        """
        Encrypt a string.
        
        Args:
            plain_text: String to encrypt (e.g., access token)
            
        Returns:
            Encrypted string (base64 encoded)
            
        Example:
            service = EncryptionService()
            encrypted = service.encrypt("shpat_abc123...")
        """
        if not plain_text:
            raise ValueError("Cannot encrypt empty string")
        
        try:
            encrypted_bytes = self.cipher.encrypt(plain_text.encode())
            return encrypted_bytes.decode()
        except Exception as e:
            raise ValueError(f"Encryption failed: {e}")
    
    def decrypt(self, encrypted_text: str) -> str:
        """
        Decrypt a string.
        
        Args:
            encrypted_text: Encrypted string (from database)
            
        Returns:
            Original plain text string
            
        Example:
            service = EncryptionService()
            token = service.decrypt(store.shopify_access_token)
        """
        if not encrypted_text:
            raise ValueError("Cannot decrypt empty string")
        
        try:
            decrypted_bytes = self.cipher.decrypt(encrypted_text.encode())
            return decrypted_bytes.decode()
        except Exception as e:
            raise ValueError(
                f"Decryption failed: {e}. "
                "This usually means the ENCRYPTION_KEY has changed or the data is corrupted."
            )
    
    def rotate_key(self, old_key: str, new_key: str, encrypted_text: str) -> str:
        """
        Re-encrypt data with a new key (for key rotation).
        
        Args:
            old_key: Previous encryption key
            new_key: New encryption key
            encrypted_text: Currently encrypted text
            
        Returns:
            Text encrypted with new key
            
        Note:
            Use this if you need to rotate encryption keys.
            You'll need to update all tokens in the database.
        """
        # Decrypt with old key
        old_cipher = Fernet(old_key.encode())
        plain_text = old_cipher.decrypt(encrypted_text.encode()).decode()
        
        # Encrypt with new key
        new_cipher = Fernet(new_key.encode())
        new_encrypted = new_cipher.encrypt(plain_text.encode())
        
        return new_encrypted.decode()


# Global instance (singleton)
encryption_service = EncryptionService()