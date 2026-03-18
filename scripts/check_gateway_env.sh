#!/bin/bash
set -euo pipefail

GW_PID=$(pgrep -f openclaw-gateway | head -n1 || true)
if [ -z "${GW_PID}" ]; then
	echo "gateway_not_running"
	exit 0
fi

echo "gateway_pid=${GW_PID}"
tr '\0' '\n' < /proc/${GW_PID}/environ | grep -E 'PROXY=|NODE_USE_ENV_PROXY=' || true
