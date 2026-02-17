"""
app/models/auth.py
Authentication request/response models.
"""

from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional
from datetime import datetime


class UserRegister(BaseModel):
    """Request body for user registration."""
    email: EmailStr = Field(description="User email address")
    password: str = Field(min_length=8, description="Password (min 8 characters)")
    full_name: Optional[str] = Field(None, description="User's full name")


class UserLogin(BaseModel):
    """Request body for user login."""
    email: EmailStr = Field(description="User email address")
    password: str = Field(description="User password")


class TokenResponse(BaseModel):
    """Response after successful authentication."""
    access_token: str = Field(description="JWT access token (1 hour)")
    refresh_token: str = Field(description="JWT refresh token (30 days)")
    token_type: str = Field(default="bearer", description="Token type")
    user: "UserResponse"


class RefreshTokenRequest(BaseModel):
    """Request body for token refresh."""
    refresh_token: str = Field(description="Valid refresh token")


class UserResponse(BaseModel):
    """User information response."""
    id: str = Field(description="User UUID")
    email: str = Field(description="User email")
    full_name: Optional[str] = Field(None, description="User's full name")
    is_active: bool = Field(description="Account active status")
    created_at: datetime = Field(description="Account creation date")
    last_login_at: Optional[datetime] = Field(None, description="Last login timestamp")
    
    model_config = ConfigDict(from_attributes=True)


class UserWithStores(UserResponse):
    """User information with their stores."""
    stores: list = Field(description="List of connected Shopify stores")
    
    model_config = ConfigDict(from_attributes=True)