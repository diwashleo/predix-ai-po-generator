"""
app/services/shopify/billing.py
Shopify Billing API Service.

Uses GraphQL mutations to manage app subscriptions.
Required for Shopify App Store — you CANNOT charge merchants directly.

Billing Flow:
1. Merchant clicks "Subscribe" in your app
2. Your app calls appSubscriptionCreate → gets confirmationUrl
3. Redirect merchant to confirmationUrl (Shopify's payment page)
4. Merchant approves → Shopify redirects back to your returnUrl with charge_id
5. Your app verifies the subscription status
6. Update store.subscription_status in database

Pricing (from product spec):
- $39/month per store
- 7-day free trial
- Cancel anytime
"""

from typing import Dict, Optional
from app.services.shopify.client import ShopifyClient, gid_to_numeric
from app.config import settings


# ============================================================
# GRAPHQL MUTATIONS & QUERIES
# ============================================================

CREATE_SUBSCRIPTION_MUTATION = """
mutation AppSubscriptionCreate(
    $name: String!,
    $lineItems: [AppSubscriptionLineItemInput!]!,
    $returnUrl: URL!,
    $trialDays: Int,
    $test: Boolean
) {
    appSubscriptionCreate(
        name: $name,
        returnUrl: $returnUrl,
        lineItems: $lineItems,
        trialDays: $trialDays,
        test: $test
    ) {
        appSubscription {
            id
            name
            status
            test
            trialDays
            createdAt
            currentPeriodEnd
        }
        confirmationUrl
        userErrors {
            field
            message
        }
    }
}
"""

ACTIVE_SUBSCRIPTIONS_QUERY = """
query {
    currentAppInstallation {
        activeSubscriptions {
            id
            name
            status
            test
            trialDays
            createdAt
            currentPeriodEnd
            lineItems {
                id
                plan {
                    pricingDetails {
                        ... on AppRecurringPricing {
                            price {
                                amount
                                currencyCode
                            }
                            interval
                        }
                    }
                }
            }
        }
    }
}
"""

CANCEL_SUBSCRIPTION_MUTATION = """
mutation AppSubscriptionCancel($id: ID!) {
    appSubscriptionCancel(id: $id) {
        appSubscription {
            id
            status
        }
        userErrors {
            field
            message
        }
    }
}
"""


# ============================================================
# BILLING SERVICE
# ============================================================

class ShopifyBilling:
    """
    Manages Shopify app subscriptions via GraphQL Billing API.

    Usage:
        billing = ShopifyBilling(shop_domain, access_token)
        result = await billing.create_subscription()
        # Redirect merchant to result["confirmation_url"]
    """

    # Plan configuration (from product spec)
    PLAN_NAME = "Predix - Stockout Guard"
    PLAN_PRICE = 39.00
    PLAN_CURRENCY = "USD"
    PLAN_INTERVAL = "EVERY_30_DAYS"
    TRIAL_DAYS = 7

    def __init__(self, shop_domain: str, access_token: str):
        """
        Initialize billing service.

        Args:
            shop_domain: Shopify store domain
            access_token: Decrypted OAuth access token
        """
        self.client = ShopifyClient(shop_domain, access_token)
        self.shop_domain = shop_domain

    async def create_subscription(
        self,
        return_url: Optional[str] = None,
        is_test: bool = False
    ) -> Dict:
        """
        Create a recurring app subscription.

        This generates a confirmation URL where the merchant
        approves the charge on Shopify's payment page.

        Args:
            return_url: Where Shopify redirects after merchant approves/declines.
                        Defaults to FRONTEND_URL/billing/callback
            is_test: If True, creates a test charge (no real billing).
                     Use True for development stores.

        Returns:
            Dict with:
            - success: bool
            - confirmation_url: URL to redirect merchant to
            - subscription_id: Shopify subscription GID
            - error: Error message if failed
        """
        if not return_url:
            return_url = f"{settings.FRONTEND_URL}/billing/callback"

        variables = {
            "name": self.PLAN_NAME,
            "returnUrl": return_url,
            "trialDays": self.TRIAL_DAYS,
            "test": is_test or settings.ENVIRONMENT == "development",
            "lineItems": [
                {
                    "plan": {
                        "appRecurringPricingDetails": {
                            "price": {
                                "amount": self.PLAN_PRICE,
                                "currencyCode": self.PLAN_CURRENCY
                            },
                            "interval": self.PLAN_INTERVAL
                        }
                    }
                }
            ]
        }

        print(f"💳 Creating subscription for {self.shop_domain}")
        print(f"   Plan: {self.PLAN_NAME}")
        print(f"   Price: ${self.PLAN_PRICE}/{self.PLAN_INTERVAL}")
        print(f"   Trial: {self.TRIAL_DAYS} days")
        print(f"   Test mode: {variables['test']}")

        try:
            data = await self.client._graphql_request(
                CREATE_SUBSCRIPTION_MUTATION,
                variables
            )

            result = data.get("appSubscriptionCreate", {})
            user_errors = result.get("userErrors", [])

            if user_errors:
                error_msg = "; ".join([e.get("message", "") for e in user_errors])
                print(f"❌ Subscription creation failed: {error_msg}")
                return {
                    "success": False,
                    "error": error_msg,
                    "confirmation_url": None,
                    "subscription_id": None
                }

            confirmation_url = result.get("confirmationUrl")
            subscription = result.get("appSubscription", {})
            subscription_id = subscription.get("id", "")

            print(f"✅ Subscription created: {subscription_id}")
            print(f"   Confirmation URL: {confirmation_url[:80]}...")

            return {
                "success": True,
                "confirmation_url": confirmation_url,
                "subscription_id": gid_to_numeric(subscription_id),
                "subscription_gid": subscription_id,
                "status": subscription.get("status"),
                "trial_days": subscription.get("trialDays"),
                "test": subscription.get("test"),
                "error": None
            }

        except Exception as e:
            print(f"❌ Error creating subscription: {e}")
            return {
                "success": False,
                "error": str(e),
                "confirmation_url": None,
                "subscription_id": None
            }

    async def get_active_subscription(self) -> Optional[Dict]:
        """
        Check if the store has an active subscription.

        Uses currentAppInstallation query which doesn't need
        a specific subscription ID.

        Returns:
            Dict with subscription details if active, None if no active subscription
        """
        print(f"🔍 Checking active subscription for {self.shop_domain}...")

        try:
            data = await self.client._graphql_request(ACTIVE_SUBSCRIPTIONS_QUERY)

            installation = data.get("currentAppInstallation", {})
            subscriptions = installation.get("activeSubscriptions", [])

            if not subscriptions:
                print(f"   ℹ️  No active subscription found")
                return None

            # Return the first (most recent) active subscription
            sub = subscriptions[0]
            line_items = sub.get("lineItems", [])

            # Extract pricing from line items
            price = None
            interval = None
            if line_items:
                pricing = line_items[0].get("plan", {}).get("pricingDetails", {})
                price_obj = pricing.get("price", {})
                price = price_obj.get("amount")
                interval = pricing.get("interval")

            result = {
                "id": gid_to_numeric(sub.get("id", "")),
                "gid": sub.get("id"),
                "name": sub.get("name"),
                "status": sub.get("status"),
                "test": sub.get("test"),
                "trial_days": sub.get("trialDays"),
                "created_at": sub.get("createdAt"),
                "current_period_end": sub.get("currentPeriodEnd"),
                "price": price,
                "interval": interval
            }

            print(f"   ✅ Active subscription: {result['name']} ({result['status']})")

            return result

        except Exception as e:
            print(f"❌ Error checking subscription: {e}")
            return None

    async def cancel_subscription(self, subscription_gid: str) -> Dict:
        """
        Cancel an active subscription.

        Args:
            subscription_gid: Full Shopify GID (e.g., "gid://shopify/AppSubscription/123")
                              or numeric ID (will be converted)

        Returns:
            Dict with success status
        """
        # Ensure it's a full GID
        if not subscription_gid.startswith("gid://"):
            subscription_gid = f"gid://shopify/AppSubscription/{subscription_gid}"

        print(f"🚫 Cancelling subscription {subscription_gid} for {self.shop_domain}")

        try:
            data = await self.client._graphql_request(
                CANCEL_SUBSCRIPTION_MUTATION,
                {"id": subscription_gid}
            )

            result = data.get("appSubscriptionCancel", {})
            user_errors = result.get("userErrors", [])

            if user_errors:
                error_msg = "; ".join([e.get("message", "") for e in user_errors])
                print(f"❌ Cancellation failed: {error_msg}")
                return {"success": False, "error": error_msg}

            subscription = result.get("appSubscription", {})
            print(f"✅ Subscription cancelled. Status: {subscription.get('status')}")

            return {
                "success": True,
                "status": subscription.get("status"),
                "error": None
            }

        except Exception as e:
            print(f"❌ Error cancelling subscription: {e}")
            return {"success": False, "error": str(e)}