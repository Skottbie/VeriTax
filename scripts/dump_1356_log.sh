#!/bin/bash
set -e
LOG=/tmp/openclaw/openclaw-2026-03-18.log
if [ -f "$LOG" ]; then
  grep -n '2026-03-18T13:56\|2026-03-18T13:57' "$LOG" | tail -120 || true
else
  echo missing
fi
