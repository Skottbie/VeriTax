#!/usr/bin/env python3
"""Quick test: check Binance API rate limit status."""
import requests, time, hmac, hashlib, os
from urllib.parse import urlencode
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")
api_key = os.getenv("BINANCE_API_KEY", "")
secret = os.getenv("BINANCE_SECRET_KEY", "")
base = "https://api.binance.com"

# Test 1: server time (no auth, weight 1)
r = requests.get(f"{base}/api/v3/time", timeout=10)
print(f"[Test1] serverTime: status={r.status_code}")

# Sync time with Binance
server_time = r.json().get("serverTime", int(time.time() * 1000))
local_time = int(time.time() * 1000)
offset = server_time - local_time
print(f"  time offset: {offset}ms")

def signed_req(path, params, label):
    ts = int(time.time() * 1000) + offset
    params["timestamp"] = ts
    qs = urlencode(sorted(params.items()))
    sig = hmac.new(secret.encode(), qs.encode(), hashlib.sha256).hexdigest()
    r = requests.get(f"{base}{path}?{qs}&signature={sig}",
                     headers={"X-MBX-APIKEY": api_key}, timeout=15)
    print(f"[{label}] status={r.status_code}")
    used = r.headers.get("X-MBX-USED-WEIGHT-1M", "?")  
    print(f"  X-MBX-USED-WEIGHT-1M: {used}")
    if r.status_code != 200:
        print(f"  body: {r.text[:300]}")
        ra = r.headers.get("Retry-After", "none")
        print(f"  Retry-After: {ra}")
    return r

# Test 2: account info (weight 20)
signed_req("/api/v3/account", {"omitZeroBalances": "true"}, "account")

time.sleep(1)

# Test 3: accountSnapshot (weight 2400)
signed_req("/sapi/v1/accountSnapshot", {"type": "SPOT", "limit": 5}, "accountSnapshot")
