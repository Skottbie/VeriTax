#!/bin/bash
set -euo pipefail

detect_socks_upstream() {
  if [ -n "${HPTS_SOCKS_UPSTREAM:-}" ]; then
    echo "$HPTS_SOCKS_UPSTREAM"
    return 0
  fi

  if timeout 1 bash -lc '</dev/tcp/127.0.0.1/10808' >/dev/null 2>&1; then
    echo "127.0.0.1:10808"
    return 0
  fi

  host_ip=$(awk '/^nameserver / {print $2; exit}' /etc/resolv.conf 2>/dev/null || true)
  if [ -n "$host_ip" ] && timeout 1 bash -lc "</dev/tcp/${host_ip}/10808" >/dev/null 2>&1; then
    echo "${host_ip}:10808"
    return 0
  fi

  echo "127.0.0.1:10808"
}

UPSTREAM=$(detect_socks_upstream)
pkill -f '/home/skottbie/.npm-global/bin/hpts' || true
sleep 1
setsid nohup /home/skottbie/.npm-global/bin/hpts -s "$UPSTREAM" -p 10809 > /tmp/hpts.log 2>&1 < /dev/null &
HPTS_PID=$!
disown || true
echo "started pid=$HPTS_PID upstream=$UPSTREAM"
sleep 3
if kill -0 "$HPTS_PID" 2>/dev/null; then
  echo "process_alive=1"
else
  echo "process_alive=0"
fi
ss -tlnp | grep 10809 || true
cat /tmp/hpts.log 2>/dev/null || true
