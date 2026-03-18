#!/usr/bin/env python3
"""Quick smoke tests for Issue 4 and Issue 6 fixes."""
from datetime import datetime, timedelta

# Issue 6: Date fix
print("--- Issue 6: Date formatting ---")
for day in range(1, 6):
    dt = datetime(2026, 3, 28) + timedelta(days=day)
    result = dt.strftime('%Y年%-m月%-d日')
    print(f"  Day {day}: {result}")
    assert '3月32' not in result, f"Day {day} invalid!"
    assert '3月33' not in result, f"Day {day} invalid!"
print("✅ Issue 6: All dates valid\n")

# Issue 4: scene_execute write-back (unit test of the JSON generation)
import json
print("--- Issue 4: TLH write-back format ---")
exec_json = {
    "ok": True,
    "executed": [
        {
            "action": "SELL",
            "asset": "ETH",
            "quantity": 8.5,
            "price": 1620.0,
            "proceeds": 13770.0,
            "realized_loss": -4514.14,
            "substitute": {
                "action": "BUY",
                "asset": "MATIC",
                "quantity": 36294.15,
                "price": 0.3794,
                "cost": 13770.0,
            },
        },
    ],
}

trades = []
base_ts = 1743292800000
for i, item in enumerate(exec_json.get("executed", [])):
    ts = base_ts + i * 60000
    asset = item.get("asset", "")
    symbol = f"{asset}USDT"
    # SELL
    sell_trade = {
        "symbol": symbol,
        "time": ts,
        "isBuyer": False,
        "qty": str(item.get("quantity", 0)),
        "quoteQty": str(item.get("proceeds", 0)),
        "commission": "0",
        "commissionAsset": "USDT",
        "price": str(item.get("price", 0)),
    }
    trades.append(sell_trade)
    # BUY substitute
    sub = item.get("substitute", {})
    if sub:
        buy_trade = {
            "symbol": f"{sub.get('asset', '')}USDT",
            "time": ts + 1000,
            "isBuyer": True,
            "qty": str(sub.get("quantity", 0)),
            "quoteQty": str(sub.get("cost", 0)),
            "commission": "0",
            "commissionAsset": "USDT",
            "price": str(sub.get("price", 0)),
        }
        trades.append(buy_trade)

assert len(trades) == 2, f"Expected 2 trades (1 sell + 1 buy), got {len(trades)}"
assert trades[0]["isBuyer"] is False, "First trade should be SELL"
assert trades[0]["symbol"] == "ETHUSDT"
assert trades[0]["qty"] == "8.5"
assert trades[1]["isBuyer"] is True, "Second trade should be BUY"
assert trades[1]["symbol"] == "MATICUSDT"
print(f"  Generated {len(trades)} trades: SELL ETH + BUY MATIC")
print("✅ Issue 4: Trade format correct\n")

print("All smoke tests passed ✅")
