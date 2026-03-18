#!/bin/bash
set -euo pipefail

# Start gateway properly
echo "Starting OpenClaw Gateway 2026.3.13..."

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
    token=$(python3 - <<'PY'
import json
from pathlib import Path
cfg = json.loads(Path('/home/skottbie/.openclaw/openclaw.json').read_text(encoding='utf-8'))
print(cfg.get('channels', {}).get('telegram', {}).get('botToken', ''))
PY
)

    if [ -z "$token" ]; then
        echo "WARN: telegram botToken not found in /home/skottbie/.openclaw/openclaw.json"
        return 1
    fi

    curl -sS --max-time 8 --proxy http://127.0.0.1:10809 \
      "https://api.telegram.org/bot${token}/getMe" > /tmp/tg_getme_probe.json 2>/tmp/tg_getme_probe.err
}

start_hpts
start_telegram_watchdog

# Avoid duplicate gateway starts (causes lock timeout + noisy failures)
if pgrep -f openclaw-gateway > /dev/null; then
    GW_PID=$(pgrep -f openclaw-gateway | head -n1)
    echo "Gateway already running as PID: $GW_PID"
    echo "Skipping duplicate start."
    exit 0
fi

# Start gateway in background  
export NODE_OPTIONS="--dns-result-order=ipv4first --no-warnings"

# Force direct network for Telegram/OpenClaw. Broken inherited proxy vars can
# make deleteWebhook/getUpdates hang even when openclaw.json has proxy disabled.
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
export NODE_USE_ENV_PROXY=0

if ! probe_telegram_getme; then
    echo "WARN: Telegram getMe probe via hpts failed, restarting hpts once..."
    pkill -f '/home/skottbie/.npm-global/bin/hpts' || true
    sleep 1
    start_hpts
    if ! probe_telegram_getme; then
        echo "WARN: Telegram route still unstable before gateway start; proceeding anyway."
    fi
fi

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
