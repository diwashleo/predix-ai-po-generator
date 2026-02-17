"""
app/api/v1/billing.py
Shopify Billing API endpoints.

Manages app subscriptions via Shopify's GraphQL Billing API.
Required for Shopify App Store — cannot charge merchants directly.

Flow:
1. POST /billing/subscribe/{store_id} → Creates subscription, returns confirmation_url
2. Frontend redirects merchant to confirmation_url (Shopify payment page)
3. Merchant approves → Shopify redirects to FRONTEND_URL/billing/callback?charge_id=X
4. GET /billing/confirm/{store_id}?charge_id=X → Verifies subscription, updates store status
5. GET /billing/status/{store_id} → Check current subscription status
6. POST /billing/cancel/{store_id} → Cancel subscription
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

from app.db.session import get_db
from app.db.models.user import User
from app.db.models.store import Store
from app.api.dependencies.auth import get_current_user
from app.services.shopify.billing import ShopifyBilling
from app.services.encryption import encryption_service
from app.config import settings

router = APIRouter(
    prefix="/billing",
    tags=["billing"]
)


# ============================================================
# RESPONSE MODELS
# ============================================================

class SubscribeResponse(BaseModel):
    """Response when creating a subscription."""
    success: bool
    confirmation_url: Optional[str] = None
    subscription_id: Optional[str] = None
    message: str


class SubscriptionStatusResponse(BaseModel):
    """Current subscription status."""
    store_id: str
    subscription_status: str
    shopify_subscription_id: Optional[str] = None
    plan_name: Optional[str] = None
    price: Optional[float] = None
    trial_days: Optional[int] = None
    is_test: Optional[bool] = None
    current_period_end: Optional[str] = None


class BillingConfirmResponse(BaseModel):
    """Response after confirming subscription."""
    success: bool
    subscription_status: str
    message: str


# ============================================================
# HELPER: Get store and verify ownership
# ============================================================

def get_user_store(store_id: str, user: User, db: Session) -> Store:
    """Get store and verify the current user owns it."""
    store = db.query(Store).filter(
        Store.id == store_id,
        Store.user_id == user.id
    ).first()

    if not store:
        raise HTTPException(status_code=404, detail="Store not found")

    if not store.shopify_access_token:
        raise HTTPException(
            status_code=400,
            detail="Store not connected to Shopify"
        )

    return store


# ============================================================
# ENDPOINTS
# ============================================================

@router.post("/subscribe/{store_id}", response_model=SubscribeResponse)
async def create_subscription(
    store_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new subscription for a store.

    Returns a confirmation_url where the merchant approves the charge
    on Shopify's payment page.

    Frontend should redirect the merchant to confirmation_url.
    """
    store = get_user_store(store_id, current_user, db)

    # Check if already has active subscription
    if store.subscription_status == "active":
        raise HTTPException(
            status_code=400,
            detail="Store already has an active subscription"
        )

    # Decrypt access token
    try:
        access_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to decrypt store credentials"
        )

    # Create subscription via Shopify Billing API
    billing = ShopifyBilling(store.shopify_store_url, access_token)
    result = await billing.create_subscription()

    if not result["success"]:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to create subscription: {result['error']}"
        )

    # Store the Shopify subscription ID for later verification
    store.shopify_subscription_id = result.get("subscription_gid")
    store.subscription_status = "pending"
    db.commit()

    print(f"✅ Subscription created for store {store.shopify_store_url}")
    print(f"   Redirect merchant to: {result['confirmation_url'][:80]}...")

    return SubscribeResponse(
        success=True,
        confirmation_url=result["confirmation_url"],
        subscription_id=result.get("subscription_id"),
        message="Redirect merchant to confirmation_url to approve the subscription"
    )


@router.get("/confirm/{store_id}", response_model=BillingConfirmResponse)
async def confirm_subscription(
    store_id: str,
    charge_id: Optional[str] = Query(None, description="Charge ID from Shopify callback"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Confirm subscription after merchant approves on Shopify.

    Called after Shopify redirects back to your app.
    Verifies the subscription is active and updates store status.
    """
    store = get_user_store(store_id, current_user, db)

    # Decrypt access token
    try:
        access_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to decrypt store credentials"
        )

    # Check active subscription via Shopify API
    billing = ShopifyBilling(store.shopify_store_url, access_token)
    subscription = await billing.get_active_subscription()

    if subscription and subscription.get("status") == "ACTIVE":
        # Subscription confirmed!
        store.subscription_status = "active"
        store.shopify_subscription_id = subscription.get("gid")
        db.commit()

        print(f"✅ Subscription CONFIRMED for {store.shopify_store_url}")

        return BillingConfirmResponse(
            success=True,
            subscription_status="active",
            message="Subscription is active! You now have full access."
        )
    else:
        # Merchant may have declined or subscription is still pending
        status = subscription.get("status", "UNKNOWN") if subscription else "NOT_FOUND"
        store.subscription_status = "cancelled" if status == "DECLINED" else "trial"
        db.commit()

        print(f"⚠️  Subscription not active for {store.shopify_store_url}: {status}")

        return BillingConfirmResponse(
            success=False,
            subscription_status=store.subscription_status,
            message=f"Subscription not active. Status: {status}"
        )


@router.get("/status/{store_id}", response_model=SubscriptionStatusResponse)
async def get_subscription_status(
    store_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Check current subscription status for a store.

    Queries Shopify for the latest status (in case it changed
    externally, e.g., merchant cancelled via Shopify admin).
    """
    store = get_user_store(store_id, current_user, db)

    # Start with database status
    response = SubscriptionStatusResponse(
        store_id=str(store.id),
        subscription_status=store.subscription_status or "trial",
        shopify_subscription_id=store.shopify_subscription_id
    )

    # If store has access token, check Shopify for latest status
    try:
        access_token = encryption_service.decrypt(store.shopify_access_token)
        billing = ShopifyBilling(store.shopify_store_url, access_token)
        subscription = await billing.get_active_subscription()

        if subscription:
            response.plan_name = subscription.get("name")
            response.price = float(subscription["price"]) if subscription.get("price") else None
            response.trial_days = subscription.get("trial_days")
            response.is_test = subscription.get("test")
            response.current_period_end = subscription.get("current_period_end")

            # Sync Shopify status back to database
            shopify_status = subscription.get("status", "")
            if shopify_status == "ACTIVE":
                store.subscription_status = "active"
            elif shopify_status in ("CANCELLED", "DECLINED", "EXPIRED"):
                store.subscription_status = "cancelled"
            response.subscription_status = store.subscription_status
            db.commit()
        else:
            # No active subscription found in Shopify
            if store.subscription_status == "active":
                # Was active but Shopify says no — merchant cancelled externally
                store.subscription_status = "cancelled"
                response.subscription_status = "cancelled"
                db.commit()
                print(f"⚠️  Subscription cancelled externally for {store.shopify_store_url}")

    except Exception as e:
        print(f"⚠️  Could not check Shopify subscription status: {e}")
        # Return database status as fallback

    return response


@router.post("/cancel/{store_id}")
async def cancel_subscription(
    store_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Cancel subscription for a store.
    """
    store = get_user_store(store_id, current_user, db)

    if store.subscription_status != "active":
        raise HTTPException(
            status_code=400,
            detail="No active subscription to cancel"
        )

    if not store.shopify_subscription_id:
        # No Shopify subscription ID stored — just update locally
        store.subscription_status = "cancelled"
        db.commit()
        return {"success": True, "message": "Subscription cancelled"}

    # Decrypt access token
    try:
        access_token = encryption_service.decrypt(store.shopify_access_token)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="Failed to decrypt store credentials"
        )

    # Cancel via Shopify
    billing = ShopifyBilling(store.shopify_store_url, access_token)
    result = await billing.cancel_subscription(store.shopify_subscription_id)

    if result["success"]:
        store.subscription_status = "cancelled"
        db.commit()
        print(f"✅ Subscription cancelled for {store.shopify_store_url}")
        return {"success": True, "message": "Subscription cancelled successfully"}
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to cancel: {result['error']}"
        )