#!/usr/bin/env python3
"""Deep parse session JSONL - show all tool calls with details."""
import json, sys

path = sys.argv[1]
start_line = int(sys.argv[2]) if len(sys.argv) > 2 else 1
end_line = int(sys.argv[3]) if len(sys.argv) > 3 else 9999

with open(path) as f:
    lines = f.readlines()

for idx, raw in enumerate(lines):
    i = idx + 1
    if i < start_line or i > end_line:
        continue
    d = json.loads(raw.strip())
    t = d.get("type", "?")
    msg = d.get("message", {})
    role = msg.get("role", "?")
    content = msg.get("content", "")

    print(f"=== L{i}: type={t} role={role} ===")
    
    if isinstance(content, list):
        for j, c in enumerate(content):
            if isinstance(c, dict):
                ct = c.get("type", "?")
                if ct == "tool_use":
                    inp = json.dumps(c.get("input", {}), ensure_ascii=False)[:600]
                    print(f"  [{j}] TOOL_USE: {c.get('name','?')} input={inp}")
                elif ct == "tool_result":
                    rc = c.get("content", "")
                    if isinstance(rc, list):
                        for r in rc:
                            if isinstance(r, dict) and r.get("type") == "text":
                                print(f"  [{j}] TOOL_RESULT: {r.get('text','')[:500]}")
                    else:
                        print(f"  [{j}] TOOL_RESULT: {str(rc)[:500]}")
                elif ct == "text":
                    print(f"  [{j}] TEXT: {c.get('text','')[:300]}")
                else:
                    print(f"  [{j}] {ct}: {str(c)[:200]}")
            else:
                print(f"  [{j}] raw: {str(c)[:200]}")
    elif isinstance(content, str):
        print(f"  CONTENT: {content[:400]}")
    else:
        print(f"  RAW: {str(content)[:300]}")
