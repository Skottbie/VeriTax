#!/bin/bash
set -e
TARGET=/home/skottbie/.openclaw/openclaw.json
if [ ! -f "$TARGET" ]; then
  echo "missing:$TARGET"
  exit 1
fi
echo "FILE=$TARGET"
grep -nE 'http_proxy|https_proxy|all_proxy|"proxy"' "$TARGET" || true
