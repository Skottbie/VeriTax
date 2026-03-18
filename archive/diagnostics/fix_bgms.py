#!/usr/bin/env python3
"""One-shot: set backgroundMs=120000 in openclaw.json"""
import json
import os

config_path = os.path.expanduser("~/.openclaw/openclaw.json")
with open(config_path, "r") as f:
    config = json.load(f)
config.setdefault("tools", {}).setdefault("exec", {})["backgroundMs"] = 120000
with open(config_path, "w") as f:
    json.dump(config, f, indent=2)
print("backgroundMs set to:", config["tools"]["exec"]["backgroundMs"])
