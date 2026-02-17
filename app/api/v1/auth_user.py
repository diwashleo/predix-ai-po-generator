"""
app/api/v1/auth_user.py
User authentication endpoints (email/password).
Separate from Shopify OAuth endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from pydantic import BaseModel, EmailStr, Field
import secrets

from app.services.email.email_service import send_password_reset_email
from app.db.session import get_db
from app.db.models.user import User
from app.db.models.password_reset import PasswordResetToken
from app.models.auth import (
    UserRegister,
    UserLogin,
    TokenResponse,
    RefreshTokenRequest,
    UserResponse,
    UserWithStores
)
from app.services.auth.password import hash_password, verify_password
from app.services.auth.jwt import create_access_token, create_refresh_token, decode_token, verify_token_type
from app.api.dependencies.auth import get_current_user

router = APIRouter(prefix="/auth/user", tags=["authentication"])


# Pydantic models for password reset
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    """
    Register a new user account.
    
    Creates user with email and password.
    User can then connect Shopify stores via OAuth.
    
    Body:
        email: User email (must be unique)
        password: Password (min 8 characters)
        full_name: Optional full name
        
    Returns:
        Access token, refresh token, and user info
    """
    print(f"\n📝 New user registration: {user_data.email}")
    
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password
    password_hash = hash_password(user_data.password)
    
    # Create user
    new_user = User(
        email=user_data.email,
        password_hash=password_hash,
        full_name=user_data.full_name,
        is_active=True,
        created_at=datetime.utcnow(),
        last_login_at=datetime.utcnow()
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    print(f"✅ User created: {new_user.email} (ID: {new_user.id})")
    
    # ❌ NO WELCOME EMAIL HERE - Welcome email will be sent after Shopify store connection
    
    # Generate tokens
    access_token = create_access_token(data={
        "user_id": str(new_user.id),
        "email": new_user.email
    })
    
    refresh_token = create_refresh_token(data={
        "user_id": str(new_user.id)
    })
    
    # Convert user to response model
    user_response = UserResponse(
        id=str(new_user.id),
        email=new_user.email,
        full_name=new_user.full_name,
        is_active=new_user.is_active,
        created_at=new_user.created_at,
        last_login_at=new_user.last_login_at
    )
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=user_response
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    """
    Login with email and password.
    
    Returns access token (1 hour) and refresh token (30 days).
    
    Body:
        email: User email
        password: User password
        
    Returns:
        Access token, refresh token, and user info
    """
    print(f"\n🔐 Login attempt: {credentials.email}")
    
    # Find user
    user = db.query(User).filter(User.email == credentials.email).first()
    
    if not user:
        print(f"❌ User not found: {credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Verify password
    if not verify_password(credentials.password, user.password_hash):
        print(f"❌ Invalid password for: {credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Check if user is active
    if not user.is_active:
        print(f"❌ Inactive account: {credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive"
        )
    
    # Update last login
    user.last_login_at = datetime.utcnow()
    db.commit()
    
    print(f"✅ Login successful: {user.email}")
    
    # Generate tokens
    access_token = create_access_token(data={
        "user_id": str(user.id),
        "email": user.email
    })
    
    refresh_token = create_refresh_token(data={
        "user_id": str(user.id)
    })
    
    # Convert user to response model
    user_response = UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at
    )
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=user_response
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """
    Refresh access token using refresh token.
    
    When access token expires (after 1 hour),
    use this endpoint to get a new one without re-logging in.
    
    Body:
        refresh_token: Valid refresh token
        
    Returns:
        New access token and same refresh token
    """
    print(f"\n🔄 Token refresh request")
    
    # Decode refresh token
    payload = decode_token(token_data.refresh_token)
    
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    # Verify it's a refresh token
    if not verify_token_type(payload, "refresh"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type"
        )
    
    # Extract user_id
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    # Get user from database
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive"
        )
    
    print(f"✅ Token refreshed for: {user.email}")
    
    # Generate new access token
    new_access_token = create_access_token(data={
        "user_id": str(user.id),
        "email": user.email
    })
    
    # Convert user to response model
    user_response = UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at
    )
    
    return TokenResponse(
        access_token=new_access_token,
        refresh_token=token_data.refresh_token,  # Same refresh token
        token_type="bearer",
        user=user_response
    )


@router.get("/me", response_model=UserWithStores)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get current authenticated user info and their stores.
    
    Requires valid access token in Authorization header.
    
    Headers:
        Authorization: Bearer <access_token>
        
    Returns:
        User info with list of connected Shopify stores
    """
    # Refresh user with stores relationship
    db.refresh(current_user)
    
    # Convert stores to dict format
    stores_data = []
    for store in current_user.stores:
        stores_data.append({
            "id": str(store.id),
            "shopify_store_url": store.shopify_store_url,
            "subscription_status": store.subscription_status,
            "last_sync_at": store.last_sync_at.isoformat() if store.last_sync_at else None,
            "created_at": store.created_at.isoformat()
        })
    
    return UserWithStores(
        id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.full_name,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        last_login_at=current_user.last_login_at,
        stores=stores_data
    )


@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    """
    Request password reset email.
    
    Generates a secure reset token and sends email with reset link.
    Token expires in 1 hour.
    
    Body:
        email: User's email address
        
    Returns:
        Success message (always returns success to prevent email enumeration)
    """
    print(f"🔒 Password reset requested for: {request.email}")
    
    # Find user
    user = db.query(User).filter(User.email == request.email).first()
    
    # Always return success (don't reveal if email exists for security)
    if not user:
        print(f"⚠️  User not found: {request.email}")
        return {
            "message": "If that email is registered, you'll receive a password reset link shortly."
        }
    
    # Generate secure reset token
    reset_token = secrets.token_urlsafe(32)
    
    # Save token to database
    token_record = PasswordResetToken(
        user_id=user.id,
        token=reset_token,
        expires_at=datetime.utcnow() + timedelta(hours=1)
    )
    
    db.add(token_record)
    db.commit()
    
    print(f"✅ Reset token generated for {user.email}")
    
    # Send reset email
    try:
        await send_password_reset_email(
            email=user.email,
            name=user.full_name or user.email.split('@')[0],
            reset_token=reset_token
        )
        print(f"📧 Password reset email sent to {user.email}")
    except Exception as e:
        print(f"❌ Failed to send reset email: {e}")
        # Don't raise - we still created the token
    
    return {
        "message": "If that email is registered, you'll receive a password reset link shortly."
    }


@router.post("/reset-password")
async def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    """
    Reset password using token from email.
    
    Validates the reset token and updates user's password.
    Token can only be used once and expires in 1 hour.
    
    Body:
        token: Reset token from email
        new_password: New password (min 8 characters)
        
    Returns:
        Success message
    """
    print(f"🔒 Password reset attempt with token")
    
    # Find token
    token_record = db.query(PasswordResetToken).filter(
        PasswordResetToken.token == request.token
    ).first()
    
    if not token_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    # Check if token is valid (not expired and not used)
    if not token_record.is_valid():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    # Get user
    user = db.query(User).filter(User.id == token_record.user_id).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update password
    user.password_hash = hash_password(request.new_password)
    
    # Mark token as used
    token_record.used = 'Y'
    
    db.commit()
    
    print(f"✅ Password reset successful for {user.email}")
    
    return {
        "message": "Password reset successful. You can now login with your new password."
    }


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user)
):
    """
    Logout endpoint.
    
    Note: JWT tokens are stateless, so we can't invalidate them server-side.
    Frontend should delete the tokens from storage.
    
    In production, you might want to implement a token blacklist.
    
    Returns:
        Success message
    """
    print(f"👋 User logged out: {current_user.email}")
    
    return {
        "success": True,
        "message": "Logged out successfully. Please delete tokens from client."
    }