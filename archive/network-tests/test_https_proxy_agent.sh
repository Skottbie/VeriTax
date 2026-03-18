#!/bin/bash
OCDIR="/home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw"
cd "$OCDIR"
node -e '
const { HttpsProxyAgent } = require("https-proxy-agent");
const https = require("https");

function testHttpsProxyAgent(proxyUrl, target, label) {
    return new Promise((resolve) => {
        console.log(`[${label}] https-proxy-agent via ${proxyUrl}`);
        const agent = new HttpsProxyAgent(proxyUrl);
        const start = Date.now();
        const req = https.get(target, { agent }, (res) => {
            let data = "";
            res.on("data", (chunk) => data += chunk);
            res.on("end", () => {
                console.log(`  ✅ ${res.statusCode} (${Date.now()-start}ms) ${data.slice(0,150)}`);
                resolve(true);
            });
        });
        req.on("error", (e) => {
            console.log(`  ❌ FAILED (${Date.now()-start}ms): ${e.message}`);
            resolve(false);
        });
        req.setTimeout(15000, () => {
            console.log(`  ❌ TIMEOUT (${Date.now()-start}ms)`);
            req.destroy();
            resolve(false);
        });
    });
}

(async () => {
    // Test 1: https-proxy-agent via hpts -> TG
    await testHttpsProxyAgent(
        "http://127.0.0.1:10809",
        "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe",
        "hpts->TG"
    );
    
    // Test 2: https-proxy-agent via Xray direct -> TG
    await testHttpsProxyAgent(
        "http://127.0.0.1:10808",
        "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe",
        "Xray->TG"
    );
    
    // Test 3: native fetch (no proxy) -> TG just to confirm direct fails
    try {
        console.log("[direct->TG] No proxy");
        const res = await fetch("https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe", 
            { signal: AbortSignal.timeout(10000) });
        console.log(`  ✅ ${res.status}`);
    } catch(e) {
        console.log(`  ❌ ${e.cause?.message || e.message}`);
    }
})();
'
