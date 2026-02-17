"""
app/services/shopify/webhook_manager.py
Shopify Webhook Registration & Management.

Handles:
1. Auto-registering webhooks after OAuth completion
2. Webhook topic management (register, list, delete)

Uses GraphQL webhookSubscriptionCreate mutation.
GDPR compliance webhooks are configured in Partner Dashboard (not via API).
This file handles operational webhooks like app/uninstalled.
"""

from typing import Dict, List, Optional
from app.services.shopify.client import ShopifyClient
from app.config import settings


# ============================================================
# GRAPHQL QUERIES & MUTATIONS
# ============================================================

REGISTER_WEBHOOK_MUTATION = """
mutation webhookSubscriptionCreate(
    $topic: WebhookSubscriptionTopic!,
    $webhookSubscription: WebhookSubscriptionInput!
) {
    webhookSubscriptionCreate(
        topic: $topic,
        webhookSubscription: $webhookSubscription
    ) {
        webhookSubscription {
            id
            topic
            endpoint {
                ... on WebhookHttpEndpoint {
                    callbackUrl
                }
            }
        }
        userErrors {
            field
            message
        }
    }
}
"""

LIST_WEBHOOKS_QUERY = """
query {
    webhookSubscriptions(first: 25) {
        edges {
            node {
                id
                topic
                endpoint {
                    ... on WebhookHttpEndpoint {
                        callbackUrl
                    }
                }
                createdAt
            }
        }
    }
}
"""

DELETE_WEBHOOK_MUTATION = """
mutation webhookSubscriptionDelete($id: ID!) {
    webhookSubscriptionDelete(id: $id) {
        deletedWebhookSubscriptionId
        userErrors {
            field
            message
        }
    }
}
"""


# ============================================================
# WEBHOOK TOPICS TO REGISTER
# ============================================================

# These are registered via API after OAuth (not in Partner Dashboard)
REQUIRED_WEBHOOKS = [
    {
        "topic": "APP_UNINSTALLED",
        "path": "/api/v1/webhooks/app/uninstalled"
    },
    # Add more operational webhooks here as needed:
    # {"topic": "PRODUCTS_UPDATE", "path": "/api/v1/webhooks/products/update"},
    # {"topic": "ORDERS_CREATE", "path": "/api/v1/webhooks/orders/create"},
]


# ============================================================
# WEBHOOK MANAGER
# ============================================================

class WebhookManager:
    """
    Manages Shopify webhook subscriptions via GraphQL.

    Usage:
        manager = WebhookManager(shop_domain, access_token)
        await manager.register_all_webhooks()
    """

    def __init__(self, shop_domain: str, access_token: str):
        self.client = ShopifyClient(shop_domain, access_token)
        self.shop_domain = shop_domain

    def _get_webhook_url(self, path: str) -> str:
        """
        Build the full webhook callback URL.

        Uses BACKEND_URL if set, otherwise FRONTEND_URL.
        In production, this should be your publicly accessible backend URL.
        """
        # Use BACKEND_URL if available (for webhook callbacks)
        base_url = getattr(settings, 'BACKEND_URL', None)
        if not base_url:
            # Fall back to FRONTEND_URL but warn
            base_url = settings.FRONTEND_URL
            print(f"   ⚠️  BACKEND_URL not set, using FRONTEND_URL for webhooks: {base_url}")

        return f"{base_url}{path}"

    async def register_webhook(self, topic: str, callback_url: str) -> Dict:
        """
        Register a single webhook subscription.

        Args:
            topic: Shopify webhook topic (e.g., "APP_UNINSTALLED")
            callback_url: Full HTTPS URL for webhook delivery

        Returns:
            Dict with success status and details
        """
        print(f"   📡 Registering webhook: {topic} → {callback_url}")

        try:
            data = await self.client._graphql_request(
                REGISTER_WEBHOOK_MUTATION,
                {
                    "topic": topic,
                    "webhookSubscription": {
                        "callbackUrl": callback_url,
                        "format": "JSON"
                    }
                }
            )

            result = data.get("webhookSubscriptionCreate", {})
            user_errors = result.get("userErrors", [])

            if user_errors:
                error_msg = "; ".join([e.get("message", "") for e in user_errors])
                # "already exists" is not a real error — webhook is already registered
                if "already exists" in error_msg.lower():
                    print(f"   ℹ️  Webhook {topic} already registered")
                    return {"success": True, "already_exists": True}

                print(f"   ❌ Failed to register {topic}: {error_msg}")
                return {"success": False, "error": error_msg}

            subscription = result.get("webhookSubscription", {})
            print(f"   ✅ Webhook registered: {topic} (ID: {subscription.get('id', 'N/A')})")

            return {
                "success": True,
                "id": subscription.get("id"),
                "topic": subscription.get("topic")
            }

        except Exception as e:
            print(f"   ❌ Error registering webhook {topic}: {e}")
            return {"success": False, "error": str(e)}

    async def register_all_webhooks(self) -> Dict:
        """
        Register all required webhooks for the app.

        Called after OAuth completion.

        Returns:
            Summary of registration results
        """
        print(f"🔔 Registering webhooks for {self.shop_domain}...")

        results = []
        for webhook in REQUIRED_WEBHOOKS:
            callback_url = self._get_webhook_url(webhook["path"])
            result = await self.register_webhook(webhook["topic"], callback_url)
            result["topic"] = webhook["topic"]
            results.append(result)

        success_count = sum(1 for r in results if r.get("success"))
        total = len(results)

        print(f"🔔 Webhook registration complete: {success_count}/{total} successful")

        return {
            "total": total,
            "success": success_count,
            "failed": total - success_count,
            "details": results
        }

    async def list_webhooks(self) -> List[Dict]:
        """
        List all registered webhooks for this store.
        """
        try:
            data = await self.client._graphql_request(LIST_WEBHOOKS_QUERY)
            edges = data.get("webhookSubscriptions", {}).get("edges", [])

            webhooks = []
            for edge in edges:
                node = edge.get("node", {})
                endpoint = node.get("endpoint", {})
                webhooks.append({
                    "id": node.get("id"),
                    "topic": node.get("topic"),
                    "callback_url": endpoint.get("callbackUrl"),
                    "created_at": node.get("createdAt")
                })

            return webhooks

        except Exception as e:
            print(f"❌ Error listing webhooks: {e}")
            return []

    async def delete_webhook(self, webhook_id: str) -> bool:
        """
        Delete a webhook subscription.

        Args:
            webhook_id: Full Shopify GID of the webhook subscription
        """
        try:
            data = await self.client._graphql_request(
                DELETE_WEBHOOK_MUTATION,
                {"id": webhook_id}
            )

            result = data.get("webhookSubscriptionDelete", {})
            user_errors = result.get("userErrors", [])

            if user_errors:
                print(f"❌ Failed to delete webhook: {user_errors}")
                return False

            print(f"✅ Webhook deleted: {webhook_id}")
            return True

        except Exception as e:
            print(f"❌ Error deleting webhook: {e}")
            return False