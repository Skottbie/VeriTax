#!/bin/bash
# Search OpenClaw source for how channels.telegram.proxy is used
OCDIR="/home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw/dist"

echo "=== Searching for 'telegram.*proxy' or 'proxy.*telegram' ==="
grep -r "proxy" $OCDIR/send-*.js | grep -i "telegram\|grammy\|bot\.\|baseFetch" | head -20

echo ""
echo "=== Searching for baseFetchConfig ==="
grep -rn "baseFetchConfig\|baseFetch" $OCDIR/ 2>/dev/null | head -10

echo ""
echo "=== Searching for HttpsProxyAgent ==="
grep -rn "HttpsProxyAgent\|https-proxy-agent" $OCDIR/ 2>/dev/null | head -10

echo ""
echo "=== Searching for channels.telegram.proxy handling ==="
grep -rn "channels.*proxy\|\.proxy.*http\|proxyUrl\|proxyAgent" $OCDIR/send-*.js 2>/dev/null | head -20
