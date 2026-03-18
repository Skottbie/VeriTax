#!/bin/bash
echo "=== Gateway process ==="
pgrep -af "gateway" || echo "No gateway found!"

echo ""
echo "=== OpenClaw version ==="
openclaw --version

echo ""
echo "=== Latest 5 log lines ==="
tail -5 /tmp/openclaw/openclaw-2026-03-16.log | python3 << 'PY'
import sys, json
for l in sys.stdin:
    try:
        d = json.loads(l.strip())
        ts = d.get("time", "?")
        lv = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", "")
        if isinstance(msg, dict): msg = str(msg)
        print(f"[{ts}] {lv}: {msg[:150]}")
    except:
        pass
PY

echo ""
echo "=== Port 18789 ==="
ss -tlnp | grep 18789
