#!/bin/bash
# Clear ALL proxy env vars then test
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy

echo "=== Env cleared ==="
echo "HTTP_PROXY='$HTTP_PROXY'"
echo "HTTPS_PROXY='$HTTPS_PROXY'"

echo ""
echo "=== Test 1: socks-proxy-agent (clean env) → TG ==="
cd /tmp
node --input-type=module -e '
import { SocksProxyAgent } from "socks-proxy-agent";
import https from "https";

const agent = new SocksProxyAgent("socks5://127.0.0.1:10808");

for (let i = 0; i < 3; i++) {
  const start = Date.now();
  try {
    const result = await new Promise((resolve, reject) => {
      const req = https.get("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
        agent: agent,
        timeout: 15000
      }, (res) => {
        let data = "";
        res.on("data", chunk => data += chunk);
        res.on("end", () => resolve({ status: res.statusCode, data, time: Date.now()-start }));
      });
      req.on("error", e => reject(e));
      req.on("timeout", () => { req.destroy(); reject(new Error("timeout")); });
    });
    console.log("[" + (i+1) + "] ✅ " + result.status + " (" + result.time + "ms) " + result.data.substring(0,80));
  } catch(e) {
    console.log("[" + (i+1) + "] ❌ (" + (Date.now()-start) + "ms) " + e.message);
  }
}
' 2>&1

echo ""
echo "=== Test 2: undici socks5 (clean env) → TG ==="
UNDICI_PATH="/home/skottbie/.local/share/pnpm/global/5/.pnpm/undici@7.24.3/node_modules"
NODE_PATH="$UNDICI_PATH" node -e '
const { ProxyAgent, fetch } = require("undici");
(async () => {
  for (let i = 0; i < 3; i++) {
    const start = Date.now();
    try {
      const agent = new ProxyAgent("socks5://127.0.0.1:10808");
      const c = new AbortController();
      const t = setTimeout(() => c.abort(), 15000);
      const r = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", { dispatcher: agent, signal: c.signal });
      clearTimeout(t);
      const d = await r.json();
      console.log("[" + (i+1) + "] ✅ " + r.status + " (" + (Date.now()-start) + "ms) " + JSON.stringify(d).substring(0,80));
    } catch(e) {
      console.log("[" + (i+1) + "] ❌ (" + (Date.now()-start) + "ms) " + (e.code||"") + " " + e.message);
    }
  }
})();
' 2>&1
