#!/bin/bash
echo "=== hpts status ==="
pgrep -a hpts || echo "hpts NOT RUNNING!"

echo ""
echo "=== port 10809 ==="
ss -tlnp | grep 10809 || echo "port 10809 NOT LISTENING!"

echo ""
echo "=== curl test via hpts ==="
RESULT=$(curl -s --max-time 15 -x http://127.0.0.1:10809 https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe 2>&1)
echo "$RESULT" | head -c 300
echo ""

echo ""
echo "=== Node.js fetch test via 10809 ==="
node -e '
const { ProxyAgent, fetch } = require("undici");
const agent = new ProxyAgent("http://127.0.0.1:10809");
fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
  dispatcher: agent,
  signal: AbortSignal.timeout(15000)
}).then(r => r.json()).then(d => console.log("SUCCESS:", JSON.stringify(d).slice(0,200))).catch(e => console.log("FAILED:", e.message));
' 2>&1
