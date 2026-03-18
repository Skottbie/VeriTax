#!/bin/bash
set -euo pipefail
TARGET=/home/skottbie/.openclaw/openclaw.json
sed -i 's#"proxy": ""#"proxy": "http://127.0.0.1:10809"#' "$TARGET"
echo updated
sed -n '116,128p' "$TARGET"
