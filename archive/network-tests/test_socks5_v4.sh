#!/bin/bash
UNDICI_PATH="/home/skottbie/.local/share/pnpm/global/5/.pnpm/undici@7.24.3/node_modules"

NODE_PATH="$UNDICI_PATH" node -e '
const { ProxyAgent, fetch } = require("undici");

async function test(label, proxyUrl, targetUrl, timeout) {
  console.log(`\n${label}`);
  console.log(`  Proxy: ${proxyUrl}`);
  console.log(`  Target: ${targetUrl}`);
  const start = Date.now();
  try {
    const agent = new ProxyAgent(proxyUrl);
    const controller = new AbortController();
    const t = setTimeout(() => controller.abort(), timeout);
    const res = await fetch(targetUrl, {
      dispatcher: agent,
      signal: controller.signal
    });
    clearTimeout(t);
    const text = await res.text();
    console.log(`  ✅ ${res.status} (${Date.now()-start}ms) body=${text.substring(0,100)}`);
  } catch(e) {
    console.log(`  ❌ Failed (${Date.now()-start}ms): ${e.code||""} ${e.message}`);
    if (e.cause) console.log(`  Cause: ${e.cause.message || e.cause}`);
  }
}

async function main() {
  // Test A: SOCKS5 → Google (verify socks5 works at all)
  await test("A: socks5 → Google", "socks5://127.0.0.1:10808", "https://www.google.com", 10000);
  
  // Test B: SOCKS5 → TG (longer timeout = 30s)
  await test("B: socks5 → TG API", "socks5://127.0.0.1:10808", "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", 30000);
  
  // Test C: socks5h:// → TG
  await test("C: socks5h → TG API", "socks5h://127.0.0.1:10808", "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", 30000);

  // Test D: Direct Socks5ProxyAgent
  console.log("\nD: Socks5ProxyAgent → TG API");
  try {
    const { Socks5ProxyAgent } = require("undici");
    const agent = new Socks5ProxyAgent({ uri: "socks5://127.0.0.1:10808" });
    const controller = new AbortController();
    const start = Date.now();
    const t = setTimeout(() => controller.abort(), 30000);
    const res = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", {
      dispatcher: agent,
      signal: controller.signal
    });
    clearTimeout(t);
    const data = await res.json();
    console.log(`  ✅ ${res.status} (${Date.now()-start}ms):`, JSON.stringify(data));
  } catch(e) {
    console.log(`  ❌ Failed: ${e.code||""} ${e.message}`);
    if (e.cause) console.log(`  Cause: ${e.cause.message || e.cause}`);
  }
}

main().catch(e => console.error("Fatal:", e));
' 2>&1
