#!/bin/bash
python3 -c '
import json
d = json.load(open("/home/skottbie/.openclaw/openclaw.json"))
ch = d.get("channels", {})
print(json.dumps(ch, indent=2))
'
