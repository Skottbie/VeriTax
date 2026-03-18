#!/bin/bash
# Check Xray configuration and current node
echo "=== Xray process ==="
pgrep -a xray 2>/dev/null || echo "xray not found as process name"
pgrep -a v2ray 2>/dev/null || echo "v2ray not found"

echo ""
echo "=== Try Xray API: get outbound status ==="
# Common Xray API port 
curl -s http://127.0.0.1:10085/api/ 2>/dev/null | head -c 200 || echo "No Xray API on 10085"
curl -s http://127.0.0.1:2080/api/ 2>/dev/null | head -c 200 || echo "No Xray API on 2080"

echo ""
echo "=== Test: curl SOCKS5 directly to TG (bypass hpts) ==="
curl -s --max-time 15 --socks5-hostname 127.0.0.1:10808 https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe | head -c 200
echo ""

echo ""
echo "=== Test: Node.js with socks-proxy-agent ==="
# Check if socks-proxy-agent is installed
node -e 'try { require("socks-proxy-agent"); console.log("socks-proxy-agent: AVAILABLE"); } catch(e) { console.log("socks-proxy-agent: NOT INSTALLED"); }' 2>/dev/null
node -e 'try { require("socks"); console.log("socks: AVAILABLE"); } catch(e) { console.log("socks: NOT INSTALLED"); }' 2>/dev/null
