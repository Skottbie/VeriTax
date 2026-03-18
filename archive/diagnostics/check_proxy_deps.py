#!/usr/bin/env python3
"""Check if OpenClaw has SOCKS/proxy agent dependencies."""
import json, glob, os

# Check OpenClaw package.json
paths = [
    os.path.expanduser("~/.local/share/pnpm/global/5/node_modules/openclaw/package.json"),
    os.path.expanduser("~/.local/share/pnpm/global/5/node_modules/@openclaw/gateway/package.json"),
]

for p in paths:
    if os.path.exists(p):
        with open(p) as f:
            pkg = json.load(f)
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        print(f"\n=== {p} ===")
        for k, v in deps.items():
            if any(w in k.lower() for w in ["proxy", "socks", "agent", "grammy", "fetch", "undici", "got", "axios"]):
                print(f"  {k}: {v}")

# Search for socks/proxy in node_modules
base = os.path.expanduser("~/.local/share/pnpm/global/5/node_modules")
if os.path.isdir(base):
    for d in os.listdir(base):
        if any(w in d.lower() for w in ["socks", "proxy-agent"]):
            print(f"\n[FOUND MODULE] {d}")

# Check openclaw binary for proxy references
oc_bin = os.path.expanduser("~/.local/share/pnpm/openclaw")
if os.path.exists(oc_bin):
    with open(oc_bin) as f:
        content = f.read()
    # Find require/import statements
    for line in content.split('\n'):
        if any(w in line.lower() for w in ["proxy", "socks"]):
            print(f"\n[OPENCLAW BIN] {line.strip()[:120]}")
