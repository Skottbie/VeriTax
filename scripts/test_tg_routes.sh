#!/bin/bash
set -euo pipefail
TOKEN=$(python3 - <<'PY'
import json
from pathlib import Path
cfg = json.loads(Path('/home/skottbie/.openclaw/openclaw.json').read_text(encoding='utf-8'))
print(cfg['channels']['telegram']['botToken'])
PY
)
URL="https://api.telegram.org/bot${TOKEN}/getMe"

probe_route() {
	local name="$1"
	local outfile="$2"
	shift 2
	echo "[$name]"
	: > "$outfile"

	local rc=0
	set +e
	curl -sS --max-time 12 -o "$outfile" "$@" "$URL"
	rc=$?
	set -e

	local bytes=0
	if [ -f "$outfile" ]; then
		bytes=$(wc -c < "$outfile")
	fi

	echo "exit=$rc body_bytes=$bytes"
	head -c 200 "$outfile" 2>/dev/null || true
	echo
}

probe_route "direct" "/tmp/tg_direct_body.txt"
probe_route "socks5-10808" "/tmp/tg_socks_body.txt" --socks5-hostname 127.0.0.1:10808
probe_route "http-10809" "/tmp/tg_http_body.txt" --proxy http://127.0.0.1:10809
