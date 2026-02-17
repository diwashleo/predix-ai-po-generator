"""
app/services/auth/google_oauth.py
Google OAuth utilities.
Handles Google OAuth flow for social login.
"""

from google_auth_oauthlib.flow import Flow
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from typing import Dict
from app.config import settings


class GoogleOAuth:
    """
    Google OAuth handler for "Sign in with Google".
    """
    
    def __init__(self):
        """Initialize Google OAuth flow."""
        self.client_id = settings.GOOGLE_CLIENT_ID
        self.client_secret = settings.GOOGLE_CLIENT_SECRET
        self.redirect_uri = settings.GOOGLE_REDIRECT_URI
        
        # Scopes we need
        self.scopes = [
            'openid',
            'https://www.googleapis.com/auth/userinfo.email',
            'https://www.googleapis.com/auth/userinfo.profile'
        ]
    
    def get_authorization_url(self, state: str = None) -> str:
        """
        Generate Google OAuth authorization URL.
        
        Args:
            state: CSRF protection token
            
        Returns:
            Authorization URL to redirect user to
        """
        # Create flow
        flow = Flow.from_client_config(
            client_config={
                "web": {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [self.redirect_uri]
                }
            },
            scopes=self.scopes,
            redirect_uri=self.redirect_uri
        )
        
        # Generate authorization URL
        authorization_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            state=state,
            prompt='select_account'  # Always show account selector
        )
        
        return authorization_url
    
    async def exchange_code_for_token(self, code: str) -> str:
        """
        Exchange authorization code for access token.
        
        Args:
            code: Authorization code from Google
            
        Returns:
            Access token
        """
        flow = Flow.from_client_config(
            client_config={
                "web": {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [self.redirect_uri]
                }
            },
            scopes=self.scopes,
            redirect_uri=self.redirect_uri
        )
        
        # Exchange code for token
        flow.fetch_token(code=code)
        
        # Get credentials
        credentials = flow.credentials
        
        return credentials.token
    
    def verify_token(self, token: str) -> Dict:
        """
        Verify Google ID token and extract user info.
        
        Args:
            token: Google ID token
            
        Returns:
            User info dict with email, name, picture
        """
        try:
            # Verify token
            idinfo = id_token.verify_oauth2_token(
                token,
                google_requests.Request(),
                self.client_id
            )
            
            # Extract user info
            return {
                "email": idinfo.get("email"),
                "email_verified": idinfo.get("email_verified"),
                "name": idinfo.get("name"),
                "picture": idinfo.get("picture"),
                "given_name": idinfo.get("given_name"),
                "family_name": idinfo.get("family_name"),
                "sub": idinfo.get("sub")  # Google user ID
            }
            
        except ValueError as e:
            # Token is invalid
            raise ValueError(f"Invalid token: {str(e)}")
    
    async def get_user_info(self, access_token: str) -> Dict:
        """
        Get user info from Google using access token.
        
        Args:
            access_token: Google access token
            
        Returns:
            User info dict
        """
        import httpx
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            
            if response.status_code != 200:
                raise ValueError(f"Failed to get user info: {response.text}")
            
            return response.json()