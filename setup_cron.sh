#!/usr/bin/env bash
# setup_cron.sh — VeriTax Continuous Mode cron jobs
# Run once after deploying to OpenClaw workspace.
# Creates 3 cron jobs per design.md §7.4.

set -euo pipefail

echo "[VeriTax] Setting up Continuous Mode cron jobs..."

# ─── Job 1: TLH Monitor (every 1 hour, persistent session) ───
openclaw cron add \
  --name "veritax-monitor" \
  --every 3600000 \
  --session "session:veritax-monitor" \
  --message "运行 TLH 持续监控检查。调用 optimizer-claw --mode monitor，检查所有持仓的未实现损益，与阈值对比，输出需要关注的标的。" \
  --model "gemini-3-flash" \
  --agent veritax \
  --announce \
  --channel telegram

# ─── Job 2: Daily Incremental Scan (每日凌晨 2 点 UTC) ───
openclaw cron add \
  --name "veritax-daily-scan" \
  --cron "0 2 * * *" \
  --tz "UTC" \
  --session isolated \
  --message "运行每日增量扫描。调用 scanner-claw 获取最近 24 小时新交易，更新 cost_basis，刷新 monitor_config.json 中的持仓数据。" \
  --model "gemini-3-flash" \
  --agent veritax \
  --announce \
  --channel telegram

# ─── Job 3: Quarterly Archive (每季度首日凌晨 3 点 UTC) ───
openclaw cron add \
  --name "veritax-quarterly-archive" \
  --cron "0 3 1 1,4,7,10 *" \
  --tz "UTC" \
  --session isolated \
  --message "运行季度归档。调用 scanner-claw 全量扫描本季度数据，生成 zkTLS 证明，构建 Merkle Tree，上传 IPFS，输出季度税务快照 + ProofBundle CID。" \
  --model "gemini-3-flash" \
  --agent veritax \
  --announce \
  --channel telegram

echo "[VeriTax] Cron jobs created. Verify with: openclaw cron list"
