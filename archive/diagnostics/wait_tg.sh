#!/bin/bash
echo "Waiting 40s for TG connection attempt..."
sleep 40

echo "=== TG-related log entries ==="
grep -i "telegram\|deleteWebhook\|getUpdates\|polling\|connected\|proxy\|fetch" /tmp/openclaw/openclaw-2026-03-16.log | python3 << 'PY'
import sys, json
for l in sys.stdin:
    try:
        d = json.loads(l.strip())
        ts = d.get("time", "?")
        lv = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", "")
        sub = d.get("0", "")
        if isinstance(msg, dict): msg = str(msg)
        if ts > "2026-03-16T14:36":
            print(f"[{ts}] {lv} {sub[:40]}: {msg[:150]}")
    except:
        pass
PY
