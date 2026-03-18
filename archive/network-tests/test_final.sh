#!/bin/bash
# Definitive test matrix: undici socks5 vs socks-proxy-agent, with clean env and long timeout
unset HTTP_PROXY HTTPS_PROXY http_proxy https_proxy ALL_PROXY all_proxy NO_PROXY no_proxy
UNDICI_PATH="/home/skottbie/.local/share/pnpm/global/5/.pnpm/undici@7.24.3/node_modules"

echo "=== Test A: undici SOCKS5 (clean env, 60s timeout, ipv4first) ==="
NODE_PATH="$UNDICI_PATH" node --dns-result-order=ipv4first -e '
const { ProxyAgent, fetch } = require("undici");
(async () => {
  const agent = new ProxyAgent("socks5://127.0.0.1:10808");
  const start = Date.now();
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), 60000);
  try {
    const r = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", { dispatcher: agent, signal: c.signal });
    clearTimeout(t);
    const d = await r.json();
    console.log("✅", r.status, "(" + (Date.now()-start) + "ms)", JSON.stringify(d).substring(0,80));
  } catch(e) {
    clearTimeout(t);
    console.log("❌", "(" + (Date.now()-start) + "ms)", e.code || "", e.message);
  }
})();
' 2>&1

echo ""
echo "=== Test B: socks-proxy-agent (clean env, 60s timeout, ipv4first) ==="
cd /tmp
node --dns-result-order=ipv4first --input-type=module -e '
import { SocksProxyAgent } from "socks-proxy-agent";
import https from "https";
import dns from "dns";
dns.setDefaultResultOrder("ipv4first");

const agent = new SocksProxyAgent("socks5://127.0.0.1:10808");
const start = Date.now();
const result = await new Promise((resolve, reject) => {
  const req = https.get("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
    agent: agent,
    timeout: 60000,
    family: 4,
  }, (res) => {
    let data = "";
    res.on("data", chunk => data += chunk);
    res.on("end", () => resolve({ status: res.statusCode, data, time: Date.now()-start }));
  });
  req.on("error", e => reject(e));
  req.on("timeout", () => { req.destroy(); reject(new Error("timeout")); });
}).catch(e => ({ error: e.message, time: Date.now()-start }));

if (result.error) {
  console.log("❌ (" + result.time + "ms)", result.error);
} else {
  console.log("✅", result.status, "(" + result.time + "ms)", result.data.substring(0,80));
}
' 2>&1

echo ""
echo "=== Test C: curl SOCKS5 (baseline) ==="
time curl -s --max-time 15 --noproxy '*' --socks5-hostname 127.0.0.1:10808 https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe 2>&1
