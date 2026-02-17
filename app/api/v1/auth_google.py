#app/api/v1/auth_google.py
"""
Google OAuth endpoints for "Sign in with Google".
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from datetime import datetime
import secrets

from app.db.session import get_db
from app.db.models.user import User
from app.services.auth.google_oauth import GoogleOAuth
from app.services.auth.jwt import create_access_token, create_refresh_token
from app.services.auth.password import hash_password
from app.models.auth import TokenResponse, UserResponse

router = APIRouter(prefix="/auth/google", tags=["google-auth"])


@router.get("/login")
async def google_login(request: Request):
    """
    Initiate Google OAuth flow.
    
    Redirects user to Google login page.
    After user approves, Google redirects back to /callback.
    
    Returns:
        Redirect to Google OAuth page
    """
    print(f"\n🔵 Google OAuth login initiated")
    
    # Generate CSRF token
    state = secrets.token_urlsafe(32)
    
    # TODO: Store state in Redis/session for verification
    # For now, we'll skip state verification (not recommended for production)
    
    # Initialize Google OAuth
    google_oauth = GoogleOAuth()
    
    # Get authorization URL
    auth_url = google_oauth.get_authorization_url(state=state)
    
    print(f"✅ Redirecting to Google OAuth...")
    
    return RedirectResponse(url=auth_url)


@router.get("/callback")
async def google_callback(
    code: str = Query(..., description="Authorization code from Google"),
    state: str = Query(None, description="CSRF token"),
    db: Session = Depends(get_db)
):
    """
    Handle Google OAuth callback.
    
    After user approves on Google, they're redirected here.
    We exchange the code for user info, create/login user, and return JWT tokens.
    
    Query Params:
        code: Authorization code from Google
        state: CSRF token (for security)
        
    Returns:
        Redirect to frontend with JWT tokens
    """
    print(f"\n🔵 Google OAuth callback received")
    
    # Initialize Google OAuth
    google_oauth = GoogleOAuth()
    
    try:
        # Step 1: Exchange code for access token
        print(f"🔄 Exchanging code for access token...")
        access_token = await google_oauth.exchange_code_for_token(code)
        
        # Step 2: Get user info from Google
        print(f"📋 Fetching user info from Google...")
        user_info = await google_oauth.get_user_info(access_token)
        
        email = user_info.get("email")
        name = user_info.get("name")
        picture = user_info.get("picture")
        
        if not email:
            raise HTTPException(
                status_code=400,
                detail="Email not provided by Google"
            )
        
        print(f"📧 Google email: {email}")
        print(f"👤 Name: {name}")
        
        # Step 3: Find or create user
        user = db.query(User).filter(User.email == email).first()
        
        if user:
            print(f"✅ User already exists: {user.email}")
            
            # Update last login
            user.last_login_at = datetime.utcnow()
            db.commit()
            
        else:
            print(f"✨ Creating new user account...")
            
            # Generate random password (user won't need it since they use Google)
            random_password = secrets.token_urlsafe(32)
            
            user = User(
                email=email,
                password_hash=hash_password(random_password),
                full_name=name,
                is_active=True,
                created_at=datetime.utcnow(),
                last_login_at=datetime.utcnow()
            )
            
            db.add(user)
            db.commit()
            db.refresh(user)
            
            print(f"✅ User created: {user.email} (ID: {user.id})")
        
        # Step 4: Generate JWT tokens
        print(f"🎟️  Generating JWT tokens...")
        
        jwt_access_token = create_access_token(data={
            "user_id": str(user.id),
            "email": user.email
        })
        
        jwt_refresh_token = create_refresh_token(data={
            "user_id": str(user.id)
        })
        
        print(f"✅ JWT tokens generated")
        
        # Step 5: Redirect to frontend with tokens
        frontend_url = "http://localhost:3000"  # Your frontend URL
        
        redirect_url = (
            f"{frontend_url}/auth/callback"
            f"?access_token={jwt_access_token}"
            f"&refresh_token={jwt_refresh_token}"
            f"&provider=google"
        )
        
        print(f"🔀 Redirecting to frontend...")
        
        return RedirectResponse(url=redirect_url)
        
    except Exception as e:
        print(f"❌ Google OAuth error: {e}")
        import traceback
        traceback.print_exc()
        
        raise HTTPException(
            status_code=500,
            detail=f"Google OAuth failed: {str(e)}"
        )