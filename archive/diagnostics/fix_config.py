#!/usr/bin/env python3
"""One-shot: set tools.exec.backgroundMs = 60000 in OpenClaw config."""
import json
from pathlib import Path

config_path = Path.home() / ".openclaw" / "openclaw.json"
with open(config_path, "r", encoding="utf-8") as f:
    config = json.load(f)

config.setdefault("tools", {}).setdefault("exec", {})["backgroundMs"] = 60000

with open(config_path, "w", encoding="utf-8") as f:
    json.dump(config, f, indent=2, ensure_ascii=False)

print(f"OK: tools.exec.backgroundMs = 60000 in {config_path}")
print(f"Verified: {config['tools']['exec']}")
