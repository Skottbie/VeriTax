#!/bin/bash
# Find undici version in pnpm virtual store
echo "=== undici in pnpm store ==="
find /home/skottbie/.local/share/pnpm/global/5/.pnpm -name 'package.json' -path '*/undici/*' -maxdepth 4 2>/dev/null | while read f; do
  echo "$f: $(grep '"version"' "$f" | head -1)"
done

echo ""
echo "=== Test undici SOCKS5 support ==="
# Use the actual undici from pnpm store
OC_PATH=$(dirname "$(readlink -f "$(which openclaw)")")
echo "OpenClaw bin: $(which openclaw)"
echo "OpenClaw readlink: $(readlink -f "$(which openclaw)")"

# Try to import undici from OpenClaw's context
node --input-type=module -e '
import { ProxyAgent, fetch } from "undici";

// Test 1: Can ProxyAgent accept socks5:// URL?
console.log("Test 1: ProxyAgent with socks5:// URL");
try {
  const agent = new ProxyAgent("socks5://127.0.0.1:10808");
  console.log("  ✅ ProxyAgent created with socks5:// - NO ERROR");
  console.log("  Agent type:", agent.constructor.name);
} catch(e) {
  console.log("  ❌ Failed:", e.message);
}

// Test 2: Does SocksProxyAgent exist?
console.log("\nTest 2: Check for SocksProxyAgent");
try {
  const m = await import("undici");
  console.log("  Available exports:", Object.keys(m).filter(k => k.toLowerCase().includes("socks") || k.toLowerCase().includes("proxy")).join(", "));
} catch(e) {
  console.log("  ❌ Failed:", e.message);
}

// Test 3: Try to fetch TG API through socks5 ProxyAgent
console.log("\nTest 3: Fetch TG via socks5 ProxyAgent");
try {
  const agent = new ProxyAgent("socks5://127.0.0.1:10808");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  const res = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
    dispatcher: agent,
    signal: controller.signal
  });
  clearTimeout(timeout);
  const data = await res.json();
  console.log("  ✅ SUCCESS:", JSON.stringify(data));
} catch(e) {
  console.log("  ❌ Failed:", e.message);
}

// Test 4: Try http proxy (current approach) for comparison
console.log("\nTest 4: Fetch TG via http ProxyAgent (current broken approach)");  
try {
  const agent = new ProxyAgent("http://127.0.0.1:10809");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  const res = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
    dispatcher: agent,
    signal: controller.signal
  });
  clearTimeout(timeout);
  const data = await res.json();
  console.log("  ✅ SUCCESS:", JSON.stringify(data));
} catch(e) {
  console.log("  ❌ Failed:", e.message);
}
' 2>&1
