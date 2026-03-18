#!/bin/bash
# Test undici SOCKS5 using the actual undici from OpenClaw's pnpm store
UNDICI_PATH="/home/skottbie/.local/share/pnpm/global/5/.pnpm/undici@7.24.3/node_modules"

NODE_PATH="$UNDICI_PATH" node --input-type=module -e '
import { ProxyAgent, fetch } from "undici";

// Test 1: Can ProxyAgent accept socks5:// URL?
console.log("Test 1: ProxyAgent with socks5:// URL");
try {
  const agent = new ProxyAgent("socks5://127.0.0.1:10808");
  console.log("  ✅ ProxyAgent created with socks5:// - NO ERROR");
} catch(e) {
  console.log("  ❌ Failed:", e.message);
}

// Test 2: Check SocksProxyAgent
console.log("\nTest 2: SocksProxyAgent");
try {
  const undici = await import("undici");
  const socksKeys = Object.keys(undici).filter(k => k.toLowerCase().includes("socks"));
  const proxyKeys = Object.keys(undici).filter(k => k.toLowerCase().includes("proxy"));
  console.log("  Socks exports:", socksKeys.join(", ") || "none");
  console.log("  Proxy exports:", proxyKeys.join(", ") || "none");
} catch(e) {
  console.log("  ❌ Failed:", e.message);
}

// Test 3: Fetch TG API through socks5 ProxyAgent
console.log("\nTest 3: Fetch TG via socks5://127.0.0.1:10808");
try {
  const agent = new ProxyAgent("socks5://127.0.0.1:10808");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  const res = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
    dispatcher: agent,
    signal: controller.signal
  });
  clearTimeout(timeout);
  const data = await res.json();
  console.log("  ✅ SUCCESS:", JSON.stringify(data));
} catch(e) {
  console.log("  ❌ Failed:", e.code || "", e.message);
}

// Test 4: For comparison - http proxy (hpts bridge)
console.log("\nTest 4: Fetch TG via http://127.0.0.1:10809 (hpts)");
try {
  const agent = new ProxyAgent("http://127.0.0.1:10809");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  const res = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
    dispatcher: agent,
    signal: controller.signal
  });
  clearTimeout(timeout);
  const data = await res.json();
  console.log("  ✅ SUCCESS:", JSON.stringify(data));
} catch(e) {
  console.log("  ❌ Failed:", e.code || "", e.message);
}
' 2>&1
