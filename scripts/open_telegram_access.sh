#!/bin/bash
set -euo pipefail
TARGET=/home/skottbie/.openclaw/openclaw.json
sed -i 's#"dmPolicy": "pairing"#"dmPolicy": "open"#' "$TARGET"
sed -i 's#"groupPolicy": "allowlist"#"groupPolicy": "open"#' "$TARGET"
echo updated
sed -n '116,126p' "$TARGET"
