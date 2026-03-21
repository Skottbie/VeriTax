#!/bin/bash
set -euo pipefail

# Start gateway properly
echo "Starting OpenClaw Gateway 2026.3.13..."

source /mnt/d/VeriTax/scripts/telegram_route_lib.sh

# Ensure pnpm global bin is on PATH
export PATH="/home/skottbie/.local/share/pnpm:$PATH"

# Ensure log directory exists
mkdir -p /tmp/openclaw

start_telegram_watchdog() {
    if [ "${ENABLE_TG_WATCHDOG:-1}" != "1" ]; then
        return 0
    fi

    if pgrep -f '/mnt/d/VeriTax/scripts/telegram_self_heal.sh' > /dev/null; then
        return 0
    fi

    echo "Starting Telegram self-heal watchdog..."
    setsid nohup /mnt/d/VeriTax/scripts/telegram_self_heal.sh > /tmp/veritax-telegram-heal.log 2>&1 < /dev/null &
    disown || true
}

detect_socks_upstream() {
    # Priority: explicit env override -> local loopback -> Windows host resolver IP
    if [ -n "${HPTS_SOCKS_UPSTREAM:-}" ]; then
        echo "$HPTS_SOCKS_UPSTREAM"
        return 0
    fi

    if timeout 1 bash -lc '</dev/tcp/127.0.0.1/10808' >/dev/null 2>&1; then
        echo "127.0.0.1:10808"
        return 0
    fi

    local host_ip
    host_ip=$(awk '/^nameserver / {print $2; exit}' /etc/resolv.conf 2>/dev/null || true)
    if [ -n "$host_ip" ] && timeout 1 bash -lc "</dev/tcp/${host_ip}/10808" >/dev/null 2>&1; then
        echo "${host_ip}:10808"
        return 0
    fi

    # Fallback keeps previous behavior while surfacing diagnostics.
    echo "127.0.0.1:10808"
}

start_hpts() {
    local upstream
    upstream=$(detect_socks_upstream)

    if pgrep -f '/home/skottbie/.npm-global/bin/hpts' > /dev/null; then
        return 0
    fi
    echo "Starting hpts bridge..."
    echo "hpts upstream: ${upstream}"
    setsid nohup /home/skottbie/.npm-global/bin/hpts -s "$upstream" -p 10809 > /tmp/hpts.log 2>&1 < /dev/null &
    disown || true
    sleep 2
}

probe_telegram_getme() {
    local token
    token=$(veritax_telegram_token)

    if [ -z "$token" ]; then
        echo "WARN: telegram botToken not found in /home/skottbie/.openclaw/openclaw.json"
        return 1
    fi

    veritax_telegram_probe_current "$token"
}

select_telegram_route() {
    local token
    local route_mode
    token=$(veritax_telegram_token)

    if [ -z "$token" ]; then
        echo "WARN: telegram botToken not found in /home/skottbie/.openclaw/openclaw.json"
        return 1
    fi

    if route_mode=$(veritax_telegram_sync_route "$token"); then
        echo "Telegram route selected: ${route_mode}"
        return 0
    fi

    echo "WARN: direct Telegram route unavailable, attempting hpts bridge..."
    start_hpts

    if route_mode=$(veritax_telegram_sync_route "$token"); then
        echo "Telegram route selected after hpts: ${route_mode}"
        return 0
    fi

    echo "WARN: Telegram route selection failed; config reset to direct fallback."
    return 1
}

# Avoid duplicate gateway starts (causes lock timeout + noisy failures)
if pgrep -f openclaw-gateway > /dev/null; then
    GW_PID=$(pgrep -f openclaw-gateway | head -n1)
    echo "Gateway already running as PID: $GW_PID"
    echo "Skipping duplicate start."
    exit 0
fi

# Start gateway in background  
export NODE_OPTIONS="--dns-result-order=ipv4first --no-warnings"

# Keep proxy vars for child processes (scanner.py, zkfetch_bridge.js) that need
# them to reach GFW-blocked domains like api.binance.com.
# Telegram connectivity is handled separately by select_telegram_route() which
# configures openclaw.json proxy settings independently of env vars.

if ! select_telegram_route; then
    echo "WARN: Telegram route still unstable before gateway start; proceeding anyway."
elif ! probe_telegram_getme; then
    echo "WARN: Telegram route probe failed after selection; proceeding anyway."
fi

start_telegram_watchdog

setsid nohup openclaw gateway --port 18789 --verbose >> /tmp/openclaw/openclaw-$(date +%Y-%m-%d).log 2>&1 < /dev/null &
disown
GW_PID=$!
echo "Gateway started as PID: $GW_PID"

sleep 10
echo ""
echo "=== Verify ==="
pgrep -af gateway
echo ""
ss -tlnp | grep 18789
echo ""
echo "=== Last 10 log lines ==="
tail -10 /tmp/openclaw/openclaw-$(date +%Y-%m-%d).log | python3 << 'PY'
import sys, json
for l in sys.stdin:
    try:
        d = json.loads(l.strip())
        ts = d.get("time", "?")
        lv = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", "")
        if isinstance(msg, dict): msg = str(msg)
        print(f"[{ts}] {lv}: {msg[:150]}")
    except:
        pass
PY
