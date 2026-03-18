#!/usr/bin/env python3
"""Extract full tool call details from OpenClaw session."""
import json

path = "/home/skottbie/.openclaw/agents/main/sessions/0b0d6c3c-7ae5-46fd-bfd8-a5ffd50c6942.jsonl"
with open(path) as f:
    for i, line in enumerate(f, 1):
        if i not in (8, 13, 17, 19, 21, 23, 25):
            continue
        obj = json.loads(line.strip())
        msg = obj.get("message", {})
        content = msg.get("content", [])
        if isinstance(content, list):
            for c in content:
                if isinstance(c, dict) and c.get("type") == "toolCall":
                    # Dump the full toolCall structure to understand format
                    # Remove very long text fields
                    dump = json.dumps(c, ensure_ascii=False, indent=2)
                    if len(dump) > 2000:
                        dump = dump[:2000] + "...(truncated)"
                    print(f"=== L{i} TOOL_CALL ===")
                    print(dump)
                    print()
