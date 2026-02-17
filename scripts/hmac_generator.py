import hmac, hashlib, base64
from app.config import settings
secret = settings.SHOPIFY_API_SECRET
body = '{"shop_id":123,"shop_domain":"test.myshopify.com","customer":{"id":1,"email":"test@test.com"}}'
digest = hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest()
print(base64.b64encode(digest).decode())