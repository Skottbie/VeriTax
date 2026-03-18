#!/bin/bash
# Test undici ProxyAgent through hpts - exact same as OpenClaw does
OCDIR="/home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw"

cd "$OCDIR"
node -e '
const { ProxyAgent, fetch } = require("undici");

async function test() {
    console.log("=== Test: undici ProxyAgent via hpts (10809) ===");
    const agent = new ProxyAgent("http://127.0.0.1:10809");
    
    try {
        console.log("Calling deleteWebhook...");
        const start = Date.now();
        const res = await fetch(
            "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/deleteWebhook",
            { dispatcher: agent, signal: AbortSignal.timeout(15000) }
        );
        const text = await res.text();
        console.log(`  Status: ${res.status} (${Date.now() - start}ms)`);
        console.log(`  Body: ${text.slice(0, 200)}`);
    } catch (e) {
        console.log(`  FAILED: ${e.message}`);
        console.log(`  Code: ${e.code}`);
        console.log(`  Cause: ${e.cause?.message || "none"}`);
    }
    
    try {
        console.log("\nCalling getMe...");
        const start = Date.now();
        const res = await fetch(
            "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe",
            { dispatcher: agent, signal: AbortSignal.timeout(15000) }
        );
        const text = await res.text();
        console.log(`  Status: ${res.status} (${Date.now() - start}ms)`);
        console.log(`  Body: ${text.slice(0, 200)}`);
    } catch (e) {
        console.log(`  FAILED: ${e.message}`);
    }
}

test();
'
