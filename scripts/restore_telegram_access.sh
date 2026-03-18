#!/bin/bash
set -euo pipefail
TARGET=/home/skottbie/.openclaw/openclaw.json
sed -i 's#"dmPolicy": "open"#"dmPolicy": "pairing"#' "$TARGET"
sed -i 's#"groupPolicy": "open"#"groupPolicy": "allowlist"#' "$TARGET"
echo restored
sed -n '116,126p' "$TARGET"
