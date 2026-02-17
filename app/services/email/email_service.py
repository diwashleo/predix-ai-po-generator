"""
app/services/email/email_service.py
Email service using Resend.
Handles welcome emails, password resets, and notifications.
"""

import resend
from pydantic import EmailStr
from app.config import settings
import logging

logger = logging.getLogger(__name__)

# Initialize Resend
resend.api_key = settings.RESEND_API_KEY


async def send_email(
    email_to: EmailStr,
    subject: str,
    html_content: str
):
    """
    Send an email using Resend.
    
    Args:
        email_to: Recipient email
        subject: Email subject
        html_content: HTML email body
    """
    try:
        params = {
            "from": f"{settings.MAIL_FROM_NAME} <{settings.MAIL_FROM}>",
            "to": [email_to],
            "subject": subject,
            "html": html_content,
        }
        
        email = resend.Emails.send(params)
        logger.info(f"📧 Email sent to {email_to}: {subject} (ID: {email['id']})")
        return email
        
    except Exception as e:
        logger.error(f"❌ Failed to send email to {email_to}: {e}")
        # Don't raise - email failures shouldn't block operations
        return None


async def send_welcome_email(email: EmailStr, name: str, store_name: str = None):
    """
    Send welcome email to user after Shopify store connection.
    
    Args:
        email: User's email
        name: User's name
        store_name: Shopify store name (e.g., "my-store" from "my-store.myshopify.com")
    """
    subject = "Welcome to Predix - Your Store is Connected! 🎉"
    
    # Customize message based on whether we have store name
    if store_name:
        store_greeting = f"<strong>{store_name}</strong> is now connected and being analyzed!"
    else:
        store_greeting = "Your store is now connected and being analyzed!"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                line-height: 1.6;
                color: #333;
                margin: 0;
                padding: 0;
                background-color: #f5f5f5;
            }}
            .container {{
                max-width: 600px;
                margin: 0 auto;
                background: white;
            }}
            .header {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px 30px;
                text-align: center;
            }}
            .header h1 {{
                margin: 0;
                font-size: 28px;
                font-weight: 600;
            }}
            .header p {{
                margin: 10px 0 0 0;
                opacity: 0.9;
                font-size: 16px;
            }}
            .content {{
                padding: 40px 30px;
            }}
            .content h2 {{
                color: #667eea;
                font-size: 20px;
                margin-top: 30px;
                margin-bottom: 15px;
            }}
            .button {{
                display: inline-block;
                padding: 14px 32px;
                background: #667eea;
                color: white !important;
                text-decoration: none;
                border-radius: 6px;
                margin: 25px 0;
                font-weight: 600;
            }}
            .feature {{
                background: #f8f9fa;
                padding: 20px;
                margin: 15px 0;
                border-left: 4px solid #667eea;
                border-radius: 4px;
            }}
            .feature strong {{
                color: #667eea;
                font-size: 16px;
            }}
            .tip {{
                background: #fff3cd;
                border-left: 4px solid #ffc107;
                padding: 15px;
                margin: 20px 0;
                border-radius: 4px;
            }}
            .stats {{
                background: #e8f5e9;
                border-left: 4px solid #4caf50;
                padding: 15px;
                margin: 20px 0;
                border-radius: 4px;
            }}
            .footer {{
                background: #f8f9fa;
                padding: 30px;
                text-align: center;
                color: #666;
                font-size: 13px;
            }}
            ul {{
                padding-left: 20px;
            }}
            ul li {{
                margin: 10px 0;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🎉 Welcome to Predix!</h1>
                <p>{store_greeting}</p>
            </div>
            
            <div class="content">
                <p style="font-size: 16px;">Hi <strong>{name}</strong>,</p>
                
                <p>Congratulations! Your Shopify store is now connected to <strong>Predix - Stockout Guard</strong>. 
                We're already analyzing your inventory, sales trends, and seasonality to help you prevent stockouts.</p>
                
                <div class="stats">
                    <strong>🔄 What's Happening Now:</strong>
                    <ul style="margin: 10px 0;">
                        <li>Syncing your product catalog</li>
                        <li>Analyzing last 30 days of sales data</li>
                        <li>Calculating stockout risk levels</li>
                        <li>Preparing AI-powered reorder recommendations</li>
                    </ul>
                </div>
                
                <h2>🚀 Get Started in 3 Steps</h2>
                
                <div class="feature">
                    <strong>1. Review Your Risk Dashboard</strong><br>
                    <span style="color: #666;">See which products are at high risk of stocking out and when.</span>
                </div>
                
                <div class="feature">
                    <strong>2. Check AI Recommendations</strong><br>
                    <span style="color: #666;">Get intelligent reorder quantities based on trends, seasonality, and upcoming demand.</span>
                </div>
                
                <div class="feature">
                    <strong>3. Generate Your First PO Draft</strong><br>
                    <span style="color: #666;">Create a purchase order draft in under 10 minutes - no more guessing quantities!</span>
                </div>
                
                <center>
                    <a href="{settings.FRONTEND_URL}/dashboard" class="button">Go to Dashboard →</a>
                </center>
                
                <div class="tip">
                    <strong>💡 Pro Tips to Get the Most from Predix:</strong>
                    <ul style="margin: 10px 0;">
                        <li><strong>Set Vendor Lead Times:</strong> Help us alert you at the perfect time</li>
                        <li><strong>Enable Daily Syncs:</strong> Keep your data fresh and accurate</li>
                        <li><strong>Use the Chat Feature:</strong> Ask our AI why it recommends certain quantities</li>
                        <li><strong>Adjust Coverage Days:</strong> Customize how many days of inventory you want to maintain</li>
                    </ul>
                </div>
                
                <h2>🎯 What Makes Predix Different?</h2>
                <p>Unlike basic stockout alerts that just say "7 days left," we use AI to:</p>
                <ul>
                    <li>Detect sales trends (growing vs declining products)</li>
                    <li>Factor in seasonality (winter jackets vs sunscreen)</li>
                    <li>Consider your location (Northern vs Southern hemisphere)</li>
                    <li>Account for upcoming events and holidays</li>
                    <li>Calculate safety stock based on sales volatility</li>
                </ul>
                
                <p style="margin-top: 30px;">Need help getting started? Just reply to this email - we're here to help!</p>
                
                <p style="margin-top: 20px;">Best regards,<br>
                <strong>The Predix Team</strong></p>
            </div>
            
            <div class="footer">
                <p style="margin: 0 0 10px 0;"><strong>Predix - Stockout Guard</strong></p>
                <p style="margin: 5px 0;">© 2024 Predix. All rights reserved.</p>
                <p style="margin: 5px 0; color: #999;">You received this email because you connected your Shopify store to Predix.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    await send_email(email, subject, html_content)


async def send_password_reset_email(email: EmailStr, name: str, reset_token: str):
    """
    Send password reset email.
    
    Args:
        email: User's email
        name: User's name
        reset_token: Password reset token
    """
    subject = "Reset Your Predix Password 🔒"
    
    reset_link = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                line-height: 1.6;
                color: #333;
                margin: 0;
                padding: 0;
                background-color: #f5f5f5;
            }}
            .container {{
                max-width: 600px;
                margin: 0 auto;
                background: white;
            }}
            .header {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px 30px;
                text-align: center;
            }}
            .header h1 {{
                margin: 0;
                font-size: 28px;
                font-weight: 600;
            }}
            .content {{
                padding: 40px 30px;
            }}
            .button {{
                display: inline-block;
                padding: 14px 32px;
                background: #667eea;
                color: white !important;
                text-decoration: none;
                border-radius: 6px;
                margin: 25px 0;
                font-weight: 600;
            }}
            .warning {{
                background: #fff3cd;
                border-left: 4px solid #ffc107;
                padding: 15px;
                margin: 20px 0;
                border-radius: 4px;
            }}
            .security {{
                background: #f8f9fa;
                padding: 15px;
                margin: 20px 0;
                border-radius: 4px;
                border: 1px solid #dee2e6;
            }}
            .footer {{
                background: #f8f9fa;
                padding: 30px;
                text-align: center;
                color: #666;
                font-size: 13px;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🔒 Password Reset Request</h1>
            </div>
            
            <div class="content">
                <p style="font-size: 16px;">Hi <strong>{name}</strong>,</p>
                
                <p>We received a request to reset your password for your Predix account. Click the button below to create a new password:</p>
                
                <center>
                    <a href="{reset_link}" class="button">Reset Password →</a>
                </center>
                
                <div class="warning">
                    <strong>⚠️ Important:</strong> This link will expire in <strong>1 hour</strong> for security reasons.
                </div>
                
                <div class="security">
                    <strong>🛡️ Security Tips:</strong>
                    <ul style="margin: 10px 0; padding-left: 20px;">
                        <li>If you didn't request this reset, please ignore this email</li>
                        <li>Never share your password with anyone</li>
                        <li>Use a strong, unique password for Predix</li>
                    </ul>
                </div>
                
                <p style="margin-top: 30px; color: #666; font-size: 14px;">
                    If the button doesn't work, copy and paste this link into your browser:<br>
                    <a href="{reset_link}" style="color: #667eea; word-break: break-all;">{reset_link}</a>
                </p>
                
                <p style="margin-top: 30px;">Need help? Contact our support team by replying to this email.</p>
                
                <p style="margin-top: 20px;">Best regards,<br>
                <strong>The Predix Team</strong></p>
            </div>
            
            <div class="footer">
                <p style="margin: 0 0 10px 0;"><strong>Predix - Stockout Guard</strong></p>
                <p style="margin: 5px 0;">© 2024 Predix. All rights reserved.</p>
                <p style="margin: 5px 0; color: #999;">This email was sent because a password reset was requested for your account.</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    await send_email(email, subject, html_content)