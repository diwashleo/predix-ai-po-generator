"""
Test rate limiting by hammering an endpoint with rate limits.
"""

import httpx
import asyncio

async def test_rate_limit():
    """Send multiple requests quickly to trigger rate limit."""
    
    base_url = "http://localhost:8000"
    
    # Test the auth install endpoint (has 5/minute limit)
    endpoint = "/api/v1/auth/shopify/install"
    params = {"shop": "mero-pasal-8333.myshopify.com"}
    
    print("🧪 Testing rate limiting...")
    print(f"📍 Endpoint: {endpoint}")
    print(f"🚦 Expected limit: 5 requests/minute")
    print(f"📋 This endpoint has @limiter.limit(settings.RATE_LIMIT_AUTH)\n")
    
    async with httpx.AsyncClient(follow_redirects=False) as client:
        success_count = 0
        rate_limited_count = 0
        other_errors = 0
        
        # Send 10 requests (should hit limit at 5)
        for i in range(1, 11):
            try:
                response = await client.get(
                    f"{base_url}{endpoint}",
                    params=params,
                    timeout=5.0
                )
                
                if response.status_code in [200, 302, 307]:  # Success or redirect
                    success_count += 1
                    print(f"✅ Request {i}: Success (status {response.status_code})")
                elif response.status_code == 429:
                    rate_limited_count += 1
                    print(f"🚫 Request {i}: RATE LIMITED! ✨")
                    try:
                        data = response.json()
                        print(f"   Message: {data.get('message')}")
                        print(f"   Detail: {data.get('detail')}")
                        print(f"   Retry After: {data.get('retry_after')}")
                    except:
                        print(f"   Response: {response.text[:200]}")
                else:
                    other_errors += 1
                    print(f"⚠️  Request {i}: Status {response.status_code}")
                
            except Exception as e:
                other_errors += 1
                print(f"❌ Request {i}: Exception - {e}")
            
            # Very small delay
            await asyncio.sleep(0.1)
    
    print("\n" + "="*70)
    print("✅ Test complete!")
    print("="*70)
    print(f"📊 Results:")
    print(f"   ✅ Successful: {success_count}")
    print(f"   🚫 Rate Limited (429): {rate_limited_count}")
    print(f"   ⚠️  Other Errors: {other_errors}")
    print(f"   📦 Total Requests: {success_count + rate_limited_count + other_errors}")
    print("="*70)
    
    if rate_limited_count > 0:
        print(f"\n🎉 SUCCESS! Rate limiting is WORKING!")
        print(f"   ✅ First {success_count} requests succeeded")
        print(f"   🚫 Next {rate_limited_count} requests were rate limited")
        print(f"   📊 Limit: {success_count} requests/minute (as configured)")
    else:
        print(f"\n⚠️  WARNING: No rate limits hit after {success_count + rate_limited_count + other_errors} requests")
        print(f"   Possible issues:")
        print(f"   1. RATE_LIMIT_ENABLED=false in .env")
        print(f"   2. Rate limit is higher than expected")
        print(f"   3. Limiter not properly attached to endpoint")

if __name__ == "__main__":
    asyncio.run(test_rate_limit())