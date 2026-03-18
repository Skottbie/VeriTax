#!/bin/bash
echo "=== Test 1: Node.js fetch 直连 (无代理) → TG ==="
node -e '
(async () => {
  const c = new AbortController();
  const t = setTimeout(() => c.abort(), 10000);
  try {
    const r = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {signal: c.signal});
    clearTimeout(t);
    const d = await r.json();
    console.log("✅", r.status, JSON.stringify(d).substring(0,100));
  } catch(e) {
    clearTimeout(t);
    console.log("❌", e.code || "", e.message);
  }
})();
' 2>&1

echo ""
echo "=== Test 2: Node.js https 直连 (无代理) → TG ==="
node -e '
const https = require("https");
const req = https.get("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
  timeout: 10000
}, (res) => {
  let data = "";
  res.on("data", chunk => data += chunk);
  res.on("end", () => console.log("✅", res.statusCode, data.substring(0,100)));
});
req.on("error", e => console.log("❌", e.code || "", e.message));
req.on("timeout", () => { req.destroy(); console.log("❌ timeout"); });
' 2>&1

echo ""
echo "=== Test 3: curl 直连 (无代理) → TG ==="
curl -s --max-time 10 --noproxy '*' https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe 2>&1

echo ""
echo "=== Test 4: Node.js DNS resolution for api.telegram.org ==="
node -e '
const dns = require("dns");
dns.resolve4("api.telegram.org", (err, addrs) => {
  if (err) console.log("❌ DNS error:", err.message);
  else console.log("✅ IPv4:", addrs.join(", "));
});
dns.resolve6("api.telegram.org", (err, addrs) => {
  if (err) console.log("❌ IPv6:", err.message);
  else console.log("✅ IPv6:", addrs.join(", "));
});
' 2>&1

echo ""
echo "=== Test 5: env proxy vars ==="
echo "HTTP_PROXY=$HTTP_PROXY"
echo "HTTPS_PROXY=$HTTPS_PROXY"
echo "ALL_PROXY=$ALL_PROXY"
echo "NO_PROXY=$NO_PROXY"
echo "http_proxy=$http_proxy"
echo "https_proxy=$https_proxy"
