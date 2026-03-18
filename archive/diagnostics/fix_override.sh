#!/bin/bash
# Fix systemd override: change proxy port 10808 -> 10809 (hpts bridge)
OVERRIDE=~/.config/systemd/user/openclaw-gateway.service.d/override.conf
sed -i 's/127.0.0.1:10808/127.0.0.1:10809/g' "$OVERRIDE"
echo "=== override.conf after fix ==="
cat "$OVERRIDE"
