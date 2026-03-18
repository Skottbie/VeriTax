#!/bin/bash
# Check hpts logs and test with explicit connect timeout
echo "=== hpts log ==="
cat /tmp/hpts.log 2>/dev/null | tail -20 || echo "no hpts.log"

echo ""
echo "=== Test undici with extended timeout ==="
cd /home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw
node -e '
const { ProxyAgent, fetch } = require("undici");

async function test() {
    console.log("Testing ProxyAgent with 30s connect timeout...");
    const agent = new ProxyAgent({
        uri: "http://127.0.0.1:10809",
        proxyTls: {},
        requestTls: {},
        connect: {
            timeout: 30000,
            autoSelectFamily: false
        }
    });
    const start = Date.now();
    try {
        const res = await fetch(
            "https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe",
            { dispatcher: agent, signal: AbortSignal.timeout(30000) }
        );
        const text = await res.text();
        console.log(`✅ ${res.status} (${Date.now()-start}ms) ${text.slice(0,200)}`);
    } catch (e) {
        console.log(`❌ FAILED (${Date.now()-start}ms): ${e.cause?.message || e.message}`);
    }
}

test();
' 2>&1

echo ""
echo "=== hpts log after test ==="
cat /tmp/hpts.log 2>/dev/null | tail -10 || echo "no new logs"
