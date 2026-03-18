#!/bin/bash
echo "=== Test 1: curl SOCKS5 直连 Xray → TG ==="
curl -v --max-time 15 --socks5-hostname 127.0.0.1:10808 https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe 2>&1

echo ""
echo "=== Test 2: curl HTTP CONNECT 直连 Xray → TG ==="
curl -v --max-time 15 -x http://127.0.0.1:10808 https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe 2>&1

echo ""
echo "=== Test 3: curl SOCKS5 直连 Xray → Google ==="
curl -s --max-time 10 --socks5-hostname 127.0.0.1:10808 https://www.google.com -o /dev/null -w "HTTP %{http_code} (%{time_total}s)\n" 2>&1

echo ""
echo "=== Test 4: hpts 是否还在运行？==="
ps aux | grep hpts | grep -v grep

echo ""
echo "=== Test 5: curl 通过 hpts → TG ==="
curl -v --max-time 15 -x http://127.0.0.1:10809 https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe 2>&1
