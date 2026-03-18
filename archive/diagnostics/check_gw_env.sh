#!/bin/bash
PID=$(pgrep -f "openclaw.*gateway" | head -1)
echo "Gateway PID: $PID"
if [ -n "$PID" ]; then
    echo "--- Environment vars with proxy/port ---"
    cat /proc/$PID/environ | tr '\0' '\n' | grep -iE 'proxy|10808|10809' || echo "(no proxy env vars found)"
    echo "--- openclaw.json proxy setting ---"
    grep -o '"proxy":"[^"]*"' ~/.openclaw/openclaw.json || echo "(no proxy in config)"
    echo "--- override.conf ---"
    cat ~/.config/systemd/user/openclaw-gateway.service.d/override.conf 2>/dev/null || echo "(no override.conf)"
else
    echo "No Gateway process found!"
fi
