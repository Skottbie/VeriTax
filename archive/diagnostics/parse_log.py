#!/usr/bin/env python3
import json, sys

log_path = "/tmp/openclaw/openclaw-2026-03-16.log"
try:
    with open(log_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
                ts = d.get("time", "?")[-12:]
                lvl = d["_meta"]["logLevelName"]
                m0 = str(d.get("0", ""))[:60]
                m1 = str(d.get("1", ""))[:100]
                m2 = str(d.get("2", ""))[:60]
                print(f"{ts} [{lvl}] {m0}")
                if m1.strip():
                    print(f"    -> {m1}")
                if m2.strip():
                    print(f"    => {m2}")
            except Exception as e:
                print(f"PARSE_ERR: {e}")
except FileNotFoundError:
    print(f"ERROR: {log_path} not found")
