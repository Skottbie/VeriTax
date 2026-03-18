#!/bin/bash
OCDIR="/home/skottbie/.local/share/pnpm/global/5/node_modules/openclaw/dist"
FILE="$OCDIR/send-BE9jWQxs.js"

echo "=== makeProxyFetch ==="
grep -n "makeProxyFetch\|function makeProxy" "$FILE" | head -5

echo ""
echo "=== resolveTelegramFetch full function ==="
grep -n "resolveTelegramFetch" "$FILE" | head -5

echo ""
echo "=== Lines around line 802 (setGlobalDispatcher) ==="
sed -n '795,815p' "$FILE"

echo ""
echo "=== Lines around line 850-870 (resolveTelegramFetch) ==="
sed -n '845,875p' "$FILE"

echo ""
echo "=== Lines around line 1415-1430 (proxy usage) ==="
sed -n '1415,1435p' "$FILE"
