#!/bin/bash
echo "=== Check hpts ==="
pgrep -a hpts || { echo "hpts dead, restarting..."; nohup /home/skottbie/.npm-global/bin/hpts -s 127.0.0.1:10808 -p 10809 > /tmp/hpts.log 2>&1 & sleep 2; }
ss -tlnp | grep 10809

echo ""
echo "=== OpenClaw version ==="
openclaw --version 2>/dev/null

echo ""
echo "=== Restart Gateway ==="
kill -HUP 235 2>/dev/null
sleep 1
GW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "Killing GW PID: $GW_PID"
kill $GW_PID 2>/dev/null
sleep 15

NEW_PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "New GW PID: $NEW_PID"

echo ""
echo "=== Wait 40s for TG connection ==="
sleep 40

echo ""
echo "=== TG log entries (latest) ==="
grep "telegram\|deleteWebhook\|getUpdates\|polling\|connected" /tmp/openclaw/openclaw-2026-03-16.log | python3 -c '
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
        if ts > "2026-03-16T14:30":
            print(f"[{ts}] {level}: {msg[:150]}")
    except:
        pass
' | tail -25
