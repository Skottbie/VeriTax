#!/bin/bash
set -euo pipefail

# Lightweight self-heal loop for intermittent Telegram transport failures.
# It checks Telegram getMe via local hpts proxy and triggers staged recovery.

ROOT_DIR="/mnt/d/VeriTax"
LOG_FILE="/tmp/veritax-telegram-heal.log"
FAIL_THRESHOLD="${TG_HEAL_FAIL_THRESHOLD:-3}"
CHECK_INTERVAL="${TG_HEAL_CHECK_INTERVAL:-20}"

log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE" >/dev/null
}

get_bot_token() {
  python3 - <<'PY'
import json
from pathlib import Path
cfg = json.loads(Path('/home/skottbie/.openclaw/openclaw.json').read_text(encoding='utf-8'))
print(cfg.get('channels', {}).get('telegram', {}).get('botToken', ''))
PY
}

probe_telegram() {
  local token="$1"
  curl -sS --max-time 8 --proxy http://127.0.0.1:10809 "https://api.telegram.org/bot${token}/getMe" >/tmp/tg_heal_probe.json 2>/tmp/tg_heal_probe.err
}

restart_gateway() {
  local gw_pid
  gw_pid=$(pgrep -f openclaw-gateway | head -n1 || true)
  if [ -n "$gw_pid" ]; then
    log "recovery: killing gateway pid=$gw_pid"
    kill "$gw_pid" || true
    sleep 2
  fi
  log "recovery: starting gateway via start_gw.sh"
  (cd "$ROOT_DIR" && ./start_gw.sh) >> "$LOG_FILE" 2>&1 || true
}

main() {
  local token
  token=$(get_bot_token)
  if [ -z "$token" ]; then
    log "fatal: empty telegram bot token"
    exit 1
  fi

  local fail_count=0
  log "watchdog started (threshold=$FAIL_THRESHOLD interval=${CHECK_INTERVAL}s)"

  while true; do
    if probe_telegram "$token"; then
      if [ "$fail_count" -gt 0 ]; then
        log "probe ok (recovered after failures=$fail_count)"
      fi
      fail_count=0
    else
      fail_count=$((fail_count + 1))
      log "probe failed count=$fail_count"

      if [ "$fail_count" -ge "$FAIL_THRESHOLD" ]; then
        log "recovery: restarting hpts"
        (cd "$ROOT_DIR/scripts" && ./restart_hpts.sh) >> "$LOG_FILE" 2>&1 || true

        if ! probe_telegram "$token"; then
          log "recovery: hpts restart not enough, restarting gateway"
          restart_gateway
        fi

        fail_count=0
      fi
    fi

    sleep "$CHECK_INTERVAL"
  done
}

main
