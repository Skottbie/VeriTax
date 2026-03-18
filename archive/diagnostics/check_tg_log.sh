#!/bin/bash
# Extract just the key telegram log messages after latest restart
echo "=== Latest telegram log entries (after PID 2353 start) ==="
grep "telegram" /tmp/openclaw/openclaw-2026-03-16.log | python3 -c '
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        d = json.loads(line)
        ts = d.get("time", "?")
        level = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", "")
        if isinstance(msg, dict):
            msg = str(msg)
        # Only show entries after 14:10 (latest restart)
        if ts > "2026-03-16T14:10":
            print(f"[{ts}] {level}: {msg}")
    except:
        pass
' | tail -20
