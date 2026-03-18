#!/bin/bash
# Fix OpenClaw proxy: change 10808 -> 10809 (hpts bridge port)
sed -i 's/http:\/\/127.0.0.1:10808/http:\/\/127.0.0.1:10809/g' ~/.openclaw/openclaw.json
echo "=== Proxy config after fix ==="
grep proxy ~/.openclaw/openclaw.json
