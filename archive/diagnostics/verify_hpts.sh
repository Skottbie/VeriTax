#!/bin/bash
echo "=== hpts status ==="
pgrep -a hpts

echo ""
echo "=== port 10809 ==="
ss -tlnp | grep 10809

echo ""
echo "=== curl test ==="
curl -s --max-time 15 -x http://127.0.0.1:10809 \
  https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe
echo ""
