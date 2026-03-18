#!/usr/bin/env bash
# emergency_stop.sh — 紧急停机：禁用所有 demo cron 并杀死 gateway
# 使用方法:
#   wsl -d Ubuntu -- bash /home/skottbie/.openclaw/workspace/emergency_stop.sh
# 或（从 Windows）:
#   wsl -d Ubuntu -- bash -c 'cd /home/skottbie/.openclaw/workspace && bash emergency_stop.sh'

set -euo pipefail

CRON_JOBS_FILE="${HOME}/.openclaw/cron/jobs.json"

echo "🚨 VeriTax Emergency Stop"
echo "========================="

# --- Step 1: 禁用 jobs.json 里所有 demo 相关 cron ---
if [ -f "${CRON_JOBS_FILE}" ]; then
    DISABLED_COUNT=$(python3 -c '
import json, sys
from pathlib import Path

p = Path(sys.argv[1])
data = json.loads(p.read_text(encoding="utf-8"))
count = 0
for job in data.get("jobs", []):
    name = (job.get("name") or "").lower()
    payload_text = (job.get("payload", {}).get("text") or job.get("payload", {}).get("message") or "").lower()
    is_demo = "veritax" in name or "demo" in name or "veritax" in payload_text or "demo_director" in payload_text
    if is_demo and job.get("enabled", True):
        job["enabled"] = False
        count += 1
p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print(count)
' "${CRON_JOBS_FILE}")
    echo "✅ 已禁用 ${DISABLED_COUNT} 个 demo cron job"
else
    echo "⚠️  ${CRON_JOBS_FILE} 不存在，跳过"
fi

# --- Step 2: 杀死 gateway 进程 ---
GW_PIDS=$(pgrep -f "openclaw-gateway" || true)
if [ -n "${GW_PIDS}" ]; then
    echo "🔪 正在杀死 gateway 进程: ${GW_PIDS}"
    kill ${GW_PIDS} 2>/dev/null || true
    sleep 1
    # 确认已停
    REMAINING=$(pgrep -f "openclaw-gateway" || true)
    if [ -n "${REMAINING}" ]; then
        echo "⚠️  SIGTERM 未生效，发送 SIGKILL..."
        kill -9 ${REMAINING} 2>/dev/null || true
        sleep 1
    fi
    FINAL=$(pgrep -f "openclaw-gateway" || true)
    if [ -z "${FINAL}" ]; then
        echo "✅ gateway 已停止"
    else
        echo "❌ gateway 仍在运行: ${FINAL}"
        exit 1
    fi
else
    echo "ℹ️  gateway 未运行"
fi

# --- Step 3: 清理 manage_demo_cron.sh 的状态文件 ---
STATE_DIR="${TMPDIR:-/tmp}/veritax-demo"
if [ -d "${STATE_DIR}" ]; then
    rm -f "${STATE_DIR}/demo_scan_job_id" \
          "${STATE_DIR}/demo_monitor_job_id" \
          "${STATE_DIR}/demo_archive_job_id"
    echo "✅ 已清理 cron job id 文件"
fi

echo ""
echo "🛑 紧急停机完成。Gateway 已停止，所有 demo cron 已禁用。"
echo "   重新启动 gateway: openclaw gateway --port 18789 --verbose"
