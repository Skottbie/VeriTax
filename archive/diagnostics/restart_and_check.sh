#!/bin/bash
echo "Killing current Gateway..."
GW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "  Current PID: $GW_PID"
kill $GW_PID 2>/dev/null
echo "  Waiting 15s for auto-restart..."
sleep 15

NEW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "  New PID: $NEW_PID"

# Wait for TG to attempt connection (give it 30s)
echo ""
echo "Waiting 30s for TG connection attempt..."
sleep 30

echo ""
echo "=== Latest telegram log entries ==="
grep "telegram" /tmp/openclaw/openclaw-2026-03-16.log | python3 -c '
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
        # Only show entries from last 2 minutes
        if ts > "2026-03-16T14:15":
            print(f"[{ts}] {level}: {msg[:120]}")
    except:
        pass
' | tail -15
