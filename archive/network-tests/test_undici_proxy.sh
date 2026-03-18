#!/bin/bash
# Test exactly what OpenClaw does: EnvHttpProxyAgent + fetch to TG
cd /home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw

# Test 1: EnvHttpProxyAgent with current env vars
echo "=== Test 1: EnvHttpProxyAgent (reads from env) ==="
HTTP_PROXY=http://127.0.0.1:10809 \
HTTPS_PROXY=http://127.0.0.1:10809 \
node -e '
const { EnvHttpProxyAgent, setGlobalDispatcher, fetch } = require("undici");
const agent = new EnvHttpProxyAgent({ connect: { autoSelectFamily: false } });
setGlobalDispatcher(agent);
console.log("EnvHttpProxyAgent created, fetching...");
fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
  signal: AbortSignal.timeout(15000)
}).then(r => r.text()).then(t => console.log("SUCCESS:", t.slice(0,200))).catch(e => console.log("FAILED:", e.message));
' 2>&1

echo ""
echo "=== Test 2: ProxyAgent directly ==="
node -e '
const { ProxyAgent, fetch } = require("undici");
const agent = new ProxyAgent("http://127.0.0.1:10809");
console.log("ProxyAgent created, fetching...");
fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
  dispatcher: agent,
  signal: AbortSignal.timeout(15000)
}).then(r => r.text()).then(t => console.log("SUCCESS:", t.slice(0,200))).catch(e => console.log("FAILED:", e.message));
' 2>&1
