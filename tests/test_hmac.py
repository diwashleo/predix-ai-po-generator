import hmac, hashlib, base64

# Read your secret from .env
secret = open('.env').read().split('SHOPIFY_API_SECRET=')[1].split('\n')[0].strip()

# Test payloads for each webhook
payloads = {
    "data_request": '{"shop_id":123,"shop_domain":"mero-pasal-8333.myshopify.com","customer":{"id":1,"email":"test@test.com"},"data_request":{"id":99}}',
    "customers_redact": '{"shop_id":123,"shop_domain":"mero-pasal-8333.myshopify.com","customer":{"id":1,"email":"test@test.com"},"orders_to_redact":[]}',
    "shop_redact": '{"shop_id":123,"shop_domain":"test-store.myshopify.com"}',
    "app_uninstalled": '{"id":123,"myshopify_domain":"test-store.myshopify.com"}'
}

for name, body in payloads.items():
    digest = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
    h = base64.b64encode(digest).decode()
    print(f"\n{name}:")
    print(f"HMAC: {h}")