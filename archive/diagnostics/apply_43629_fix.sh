#!/bin/bash
# Apply fix from OpenClaw issue #43629:
# Clear global proxy env vars, use channels.telegram.proxy as dedicated proxy

python3 << 'PYEOF'
import json

with open("/home/skottbie/.openclaw/openclaw.json", "r") as f:
    config = json.load(f)

# Add env.vars to clear ALL global proxy environment variables
# This prevents interference with channels.telegram.proxy
config["env"] = {
    "vars": {
        "HTTP_PROXY": "",
        "HTTPS_PROXY": "",
        "http_proxy": "",
        "https_proxy": "",
        "ALL_PROXY": "",
        "all_proxy": ""
    }
}

# Verify channels.telegram.proxy is set
tg = config.get("channels", {}).get("telegram", {})
print(f"channels.telegram.proxy = {tg.get('proxy', 'NOT SET')}")

with open("/home/skottbie/.openclaw/openclaw.json", "w") as f:
    json.dump(config, f, indent=2)

print("openclaw.json updated with env.vars (global proxy cleared)")
PYEOF

echo ""
echo "=== Verify env section ==="
python3 -c '
import json
d = json.load(open("/home/skottbie/.openclaw/openclaw.json"))
print(json.dumps(d.get("env", {}), indent=2))
print("telegram proxy:", d["channels"]["telegram"]["proxy"])
'
