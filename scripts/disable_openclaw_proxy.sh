#!/bin/bash
set -euo pipefail
TARGET=/home/skottbie/.openclaw/openclaw.json
BACKUP=/home/skottbie/.openclaw/openclaw.json.bak-20260318-direct
cp "$TARGET" "$BACKUP"
sed -i 's#"HTTP_PROXY": "http://127.0.0.1:10809"#"HTTP_PROXY": ""#' "$TARGET"
sed -i 's#"HTTPS_PROXY": "http://127.0.0.1:10809"#"HTTPS_PROXY": ""#' "$TARGET"
sed -i 's#"http_proxy": "http://127.0.0.1:10809"#"http_proxy": ""#' "$TARGET"
sed -i 's#"https_proxy": "http://127.0.0.1:10809"#"https_proxy": ""#' "$TARGET"
sed -i 's#"ALL_PROXY": "http://127.0.0.1:10809"#"ALL_PROXY": ""#' "$TARGET"
sed -i 's#"all_proxy": "http://127.0.0.1:10809"#"all_proxy": ""#' "$TARGET"
sed -i 's#"NODE_USE_ENV_PROXY": "1"#"NODE_USE_ENV_PROXY": "0"#' "$TARGET"
sed -i 's#"proxy": "http://127.0.0.1:10809"#"proxy": ""#' "$TARGET"
echo patched
grep -nE 'HTTP_PROXY|HTTPS_PROXY|http_proxy|https_proxy|ALL_PROXY|all_proxy|NODE_USE_ENV_PROXY|"proxy"' "$TARGET" || true
