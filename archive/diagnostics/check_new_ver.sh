#!/bin/bash
OCDIR="/home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw/dist"

echo "=== New proxy-fetch file ==="
ls $OCDIR/proxy-fetch-*.js
echo ""
cat $OCDIR/proxy-fetch-*.js

echo ""
echo "=== Full gateway log ==="
cat /tmp/openclaw/openclaw-2026-03-16.log | python3 << 'PY'
import sys, json
count = 0
for l in sys.stdin:
    try:
        d = json.loads(l.strip())
        ts = d.get("time", "?")
        lv = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", "")
        if isinstance(msg, dict): msg = str(msg)
        if ts > "2026-03-16T14:37":
            count += 1
            print(f"[{ts}] {lv}: {msg[:150]}")
    except:
        pass
if count == 0:
    print("(no entries after 14:37)")
PY
