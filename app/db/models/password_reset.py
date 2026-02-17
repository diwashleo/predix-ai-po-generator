"""
app/db/models/password_reset.py
Password reset token model.
"""

from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime, timedelta
import uuid
from app.db.session import Base


class PasswordResetToken(Base):
    """
    Password reset tokens for user password recovery.
    """
    __tablename__ = "password_reset_tokens"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    token = Column(String(255), unique=True, nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    used = Column(String(1), default='N', nullable=False)  # 'Y' or 'N'
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    def is_valid(self) -> bool:
        """Check if token is still valid."""
        return (
            self.used == 'N' and 
            self.expires_at > datetime.utcnow()
        )
    
    def __repr__(self):
        return f"<PasswordResetToken(user_id={self.user_id}, expires={self.expires_at})>"