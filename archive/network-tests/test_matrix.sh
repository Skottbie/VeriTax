#!/bin/bash
OCDIR="/home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw"
cd "$OCDIR"
node -e '
const { ProxyAgent, fetch } = require("undici");

async function test(label, proxyUrl, targetUrl) {
    const agent = new ProxyAgent(proxyUrl);
    try {
        console.log(`[${label}] ${proxyUrl} -> ${targetUrl}`);
        const start = Date.now();
        const res = await fetch(targetUrl, { 
            dispatcher: agent, 
            signal: AbortSignal.timeout(10000) 
        });
        const text = await res.text();
        console.log(`  ✅ ${res.status} (${Date.now()-start}ms) ${text.slice(0,80)}`);
    } catch (e) {
        console.log(`  ❌ FAILED (${Date.now?.()-Date.now()}): ${e.cause?.message || e.message}`);
    }
}

(async () => {
    // Test 1: undici ProxyAgent via Xray direct (10808) -> Google
    await test("Xray->Google", "http://127.0.0.1:10808", "https://www.google.com/robots.txt");
    
    // Test 2: undici ProxyAgent via hpts (10809) -> Google  
    await test("hpts->Google", "http://127.0.0.1:10809", "https://www.google.com/robots.txt");
    
    // Test 3: undici ProxyAgent via Xray direct (10808) -> TG
    await test("Xray->TG", "http://127.0.0.1:10808", "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe");
    
    // Test 4: undici ProxyAgent via hpts (10809) -> TG
    await test("hpts->TG", "http://127.0.0.1:10809", "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe");
})();
'
