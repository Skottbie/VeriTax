#!/bin/bash
# Check undici version used by OpenClaw 2026.3.13
echo "=== Node.js built-in undici ==="
node -e 'const undici = require("undici"); console.log("undici version:", undici.VERSION || "unknown")'

echo ""
echo "=== OpenClaw package.json deps ==="
cat /home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw/package.json | grep -A2 undici

echo ""
echo "=== Find any undici package.json ==="
find /home/skottbie/.local/share/pnpm/global/5/node_modules/ -path '*/undici/package.json' -maxdepth 4 2>/dev/null | while read f; do
  echo "$f: $(grep '"version"' "$f")"
done

echo ""
echo "=== Latest Gateway log (last 50 lines) ==="
LOG=$(ls -t /tmp/openclaw/openclaw-*.log 2>/dev/null | head -1)
if [ -n "$LOG" ]; then
  echo "File: $LOG"
  tail -50 "$LOG"
else
  echo "No log files found"
  ls -la /tmp/openclaw/ 2>/dev/null
fi

echo ""
echo "=== Gateway process ==="
ps aux | grep openclaw | grep -v grep
