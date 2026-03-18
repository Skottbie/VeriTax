#!/bin/bash
# Restart Gateway and check TG connection
echo "Step 1: Sending SIGHUP + kill gateway..."
kill -HUP 235 2>/dev/null
GW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "  Killing PID: $GW_PID"
kill $GW_PID 2>/dev/null

echo "Step 2: Waiting 15s for auto-restart..."
sleep 15

NEW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "  New PID: $NEW_PID"

echo "Step 3: Checking env vars..."
cat /proc/$NEW_PID/environ | xargs -0 -I{} echo "  {}" | grep -i "http_proxy\|https_proxy\|all_proxy" | head -10

echo ""
echo "Step 4: Waiting 30s for TG connection..."
sleep 30

echo ""
echo "Step 5: Latest TG log entries..."
grep "telegram\|deleteWebhook\|getUpdates\|polling" /tmp/openclaw/openclaw-2026-03-16.log | python3 -c '
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try:
        d = json.loads(line)
        ts = d.get("time", "?")
        level = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", "")
        if isinstance(msg, dict): msg = str(msg)
        if ts > "2026-03-16T14:20":
            print(f"[{ts}] {level}: {msg[:150]}")
    except:
        pass
' | tail -20
