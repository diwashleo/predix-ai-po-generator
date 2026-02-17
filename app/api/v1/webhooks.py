"""
app/api/v1/webhooks.py
Shopify Webhook Handlers.

Handles:
1. GDPR Mandatory Compliance Webhooks:
   - customers/data_request
   - customers/redact
   - shop/redact

2. Operational Webhooks:
   - app/uninstalled (merchant uninstalls app)

All webhooks verify HMAC signature and return 401 if invalid.
"""

import hmac
import hashlib
import base64
from datetime import datetime
from fastapi import APIRouter, Request, Response, HTTPException
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.db.models.store import Store
from app.db.models.product import Product
from app.db.models.vendor import Vendor
from app.db.models.vendor_drafts import VendorDraft
from app.db.models.vendor_draft_items import VendorDraftItem
from app.db.models.purchase_orders import PurchaseOrder
from app.db.models.purchase_order_items import PurchaseOrderItem
from app.db.models.sales_history import SalesHistory
from app.db.models.user import User
from app.config import settings

router = APIRouter(
    prefix="/webhooks",
    tags=["webhooks"]
)


# ============================================================
# HMAC VERIFICATION
# ============================================================

def verify_webhook_hmac(body: bytes, hmac_header: str) -> bool:
    """
    Verify Shopify webhook HMAC signature.

    Shopify signs webhook payloads using HMAC-SHA256 with the
    app's API secret as the key. We must verify this to ensure
    the webhook is genuinely from Shopify.

    Args:
        body: Raw request body bytes
        hmac_header: Value of X-Shopify-Hmac-Sha256 header

    Returns:
        True if signature is valid
    """
    if not hmac_header:
        return False

    # Calculate HMAC using app's API secret
    calculated_hmac = base64.b64encode(
        hmac.new(
            settings.SHOPIFY_API_SECRET.encode("utf-8"),
            body,
            hashlib.sha256
        ).digest()
    ).decode("utf-8")

    # Constant-time comparison to prevent timing attacks
    return hmac.compare_digest(calculated_hmac, hmac_header)


# ============================================================
# HELPER: Parse webhook request with HMAC verification
# ============================================================

async def _verify_and_parse(request: Request, topic: str) -> dict:
    """
    Common helper: verify HMAC and parse JSON body.

    Args:
        request: FastAPI request
        topic: Webhook topic name (for logging)

    Returns:
        Parsed JSON payload

    Raises:
        HTTPException 401 if HMAC invalid
    """
    body = await request.body()
    hmac_header = request.headers.get("X-Shopify-Hmac-Sha256", "")

    if not verify_webhook_hmac(body, hmac_header):
        print(f"❌ GDPR webhook HMAC verification failed: {topic}")
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        import json
        return json.loads(body)
    except Exception:
        return {}


# ============================================================
# 1. CUSTOMERS DATA REQUEST
# ============================================================

@router.post("/customers/data_request")
async def customers_data_request(request: Request):
    """
    Handle customer data request webhook.

    Shopify sends this when a customer asks a store owner
    for their personal data.

    Our app does NOT store customer PII (no names, emails, addresses).
    We only store shopify_order_id in SalesHistory.
    So we log the request and return 200.
    """
    payload = await _verify_and_parse(request, "customers/data_request")

    shop_domain = payload.get("shop_domain", "unknown")
    customer = payload.get("customer", {})

    print(f"📋 GDPR: Customer data request from {shop_domain}")
    print(f"   Customer ID: {customer.get('id')}")
    print(f"   Customer Email: {customer.get('email')}")
    print(f"   ℹ️  Our app does not store customer PII - no data to return")

    return Response(status_code=200)


# ============================================================
# 2. CUSTOMERS REDACT
# ============================================================

@router.post("/customers/redact")
async def customers_redact(request: Request):
    """
    Handle customer data deletion webhook.

    Shopify sends this when a customer requests deletion
    of their personal data from a store.

    We null out shopify_order_id references in SalesHistory
    for the specified orders.
    """
    payload = await _verify_and_parse(request, "customers/redact")

    shop_domain = payload.get("shop_domain", "unknown")
    customer = payload.get("customer", {})
    orders_to_redact = payload.get("orders_to_redact", [])

    print(f"🗑️  GDPR: Customer redact request from {shop_domain}")
    print(f"   Customer ID: {customer.get('id')}")
    print(f"   Orders to redact: {orders_to_redact}")

    if orders_to_redact:
        db = SessionLocal()
        try:
            store = db.query(Store).filter(
                Store.shopify_store_url == shop_domain
            ).first()

            if store:
                redacted_count = 0
                for order_id in orders_to_redact:
                    updated = db.query(SalesHistory).filter(
                        SalesHistory.store_id == store.id,
                        SalesHistory.shopify_order_id == str(order_id)
                    ).update(
                        {"shopify_order_id": None},
                        synchronize_session=False
                    )
                    redacted_count += updated

                db.commit()
                print(f"   ✅ Redacted {redacted_count} sales records")
            else:
                print(f"   ⚠️  Store {shop_domain} not found in database")

        except Exception as e:
            print(f"   ❌ Error redacting customer data: {e}")
            db.rollback()
        finally:
            db.close()

    return Response(status_code=200)


# ============================================================
# 3. SHOP REDACT
# ============================================================

@router.post("/shop/redact")
async def shop_redact(request: Request):
    """
    Handle shop data deletion webhook.

    Shopify sends this 48 hours after a store owner uninstalls
    your app. You MUST delete all data for that store.

    Deletes: draft items, drafts, PO items, POs, sales, products,
    vendors, and the store record. User account is kept.
    """
    payload = await _verify_and_parse(request, "shop/redact")

    shop_domain = payload.get("shop_domain", "unknown")
    shop_id = payload.get("shop_id")

    print(f"🏪 GDPR: Shop redact request for {shop_domain}")
    print(f"   Shopify Shop ID: {shop_id}")

    db = SessionLocal()
    try:
        store = db.query(Store).filter(
            Store.shopify_store_url == shop_domain
        ).first()

        if not store:
            print(f"   ⚠️  Store {shop_domain} not found - may already be deleted")
            return Response(status_code=200)

        store_id = store.id
        print(f"   Found store: {store_id}")

        # Delete in order (respect foreign key constraints)

        # 1. Vendor draft items
        drafts = db.query(VendorDraft).filter(VendorDraft.store_id == store_id).all()
        draft_ids = [d.id for d in drafts]
        if draft_ids:
            items_deleted = db.query(VendorDraftItem).filter(
                VendorDraftItem.vendor_draft_id.in_(draft_ids)
            ).delete(synchronize_session=False)
            print(f"   🗑️  Deleted {items_deleted} vendor draft items")

        # 2. Vendor drafts
        drafts_deleted = db.query(VendorDraft).filter(
            VendorDraft.store_id == store_id
        ).delete(synchronize_session=False)
        print(f"   🗑️  Deleted {drafts_deleted} vendor drafts")

        # 3. Purchase order items
        pos = db.query(PurchaseOrder).filter(PurchaseOrder.store_id == store_id).all()
        po_ids = [po.id for po in pos]
        if po_ids:
            po_items_deleted = db.query(PurchaseOrderItem).filter(
                PurchaseOrderItem.purchase_order_id.in_(po_ids)
            ).delete(synchronize_session=False)
            print(f"   🗑️  Deleted {po_items_deleted} purchase order items")

        # 4. Purchase orders
        pos_deleted = db.query(PurchaseOrder).filter(
            PurchaseOrder.store_id == store_id
        ).delete(synchronize_session=False)
        print(f"   🗑️  Deleted {pos_deleted} purchase orders")

        # 5. Sales history
        sales_deleted = db.query(SalesHistory).filter(
            SalesHistory.store_id == store_id
        ).delete(synchronize_session=False)
        print(f"   🗑️  Deleted {sales_deleted} sales records")

        # 6. Products
        products_deleted = db.query(Product).filter(
            Product.store_id == store_id
        ).delete(synchronize_session=False)
        print(f"   🗑️  Deleted {products_deleted} products")

        # 7. Vendors
        vendors_deleted = db.query(Vendor).filter(
            Vendor.store_id == store_id
        ).delete(synchronize_session=False)
        print(f"   🗑️  Deleted {vendors_deleted} vendors")

        # 8. Store record
        db.delete(store)
        print(f"   🗑️  Deleted store record")

        db.commit()
        print(f"   ✅ All data for {shop_domain} has been deleted")

    except Exception as e:
        print(f"   ❌ Error during shop redact: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()

    finally:
        db.close()

    return Response(status_code=200)


# ============================================================
# 4. APP UNINSTALLED
# ============================================================

@router.post("/app/uninstalled")
async def app_uninstalled(request: Request):
    """
    Handle app uninstallation webhook.

    Shopify sends this IMMEDIATELY when a merchant uninstalls
    your app. (shop/redact comes 48 hours later.)

    Actions:
    1. Mark the store as disconnected
    2. Invalidate the access token
    3. Update subscription status
    4. Stop syncing for this store

    We do NOT delete data here — that happens in shop/redact.
    """
    payload = await _verify_and_parse(request, "app/uninstalled")

    shop_domain = payload.get("myshopify_domain") or payload.get("domain", "unknown")
    shop_id = payload.get("id")

    print(f"🔌 APP UNINSTALLED: {shop_domain}")
    print(f"   Shopify Shop ID: {shop_id}")

    db = SessionLocal()
    try:
        # Find store by domain — try multiple domain fields
        store = db.query(Store).filter(
            Store.shopify_store_url == shop_domain
        ).first()

        # Also try without .myshopify.com suffix
        if not store and shop_domain:
            store = db.query(Store).filter(
                Store.shopify_store_url.contains(shop_domain.split(".")[0])
            ).first()

        if not store:
            print(f"   ⚠️  Store {shop_domain} not found in database")
            return Response(status_code=200)

        print(f"   Found store: {store.id} (user: {store.user_id})")

        # 1. Clear the access token (it's now invalid anyway)
        store.shopify_access_token = None
        print(f"   🔑 Access token cleared")

        # 2. Mark store as disconnected
        store.is_active = False if hasattr(store, 'is_active') else None
        print(f"   🔌 Store marked as disconnected")

        # 3. Update subscription status
        store.subscription_status = "cancelled"
        print(f"   💳 Subscription status → cancelled")

        # 4. Record uninstall timestamp
        store.uninstalled_at = datetime.utcnow() if hasattr(store, 'uninstalled_at') else None
        print(f"   📅 Uninstall timestamp recorded")

        db.commit()
        print(f"   ✅ Store {shop_domain} marked as uninstalled")
        print(f"   ℹ️  Data will be deleted when shop/redact webhook arrives (48 hours)")

    except Exception as e:
        print(f"   ❌ Error handling uninstall: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()

    finally:
        db.close()

    return Response(status_code=200)