#!/usr/bin/env python3
"""Extract tool calls from OpenClaw session JSONL (handles toolCall type)."""
import json

path = "/home/skottbie/.openclaw/agents/main/sessions/0b0d6c3c-7ae5-46fd-bfd8-a5ffd50c6942.jsonl"
with open(path) as f:
    for i, line in enumerate(f, 1):
        if i < 8 or i > 27:
            continue
        obj = json.loads(line.strip())
        t = obj.get("type", "")
        msg = obj.get("message", {})
        role = msg.get("role", "")
        content = msg.get("content", "")
        if isinstance(content, list):
            for c in content:
                if not isinstance(c, dict):
                    continue
                ct = c.get("type", "")
                if ct == "toolCall":
                    fn = c.get("function", {})
                    name = fn.get("name", c.get("name", ""))
                    args = fn.get("arguments", c.get("input", ""))
                    if isinstance(args, str):
                        args_str = args[:500]
                    else:
                        args_str = json.dumps(args, ensure_ascii=False)[:500]
                    print(f"L{i}: TOOL_CALL: {name}")
                    print(f"  args: {args_str}")
                elif ct == "text":
                    if role == "toolResult":
                        print(f"L{i}: TOOL_RESULT: {c.get('text','')[:800]}")
                    elif role == "assistant":
                        print(f"L{i}: ASSISTANT: {c.get('text','')[:300]}")
                else:
                    # Dump the whole content item to understand the structure
                    print(f"L{i}: UNKNOWN type={ct} keys={list(c.keys())[:10]}")
        elif isinstance(content, str):
            print(f"L{i}: {role}: {content[:300]}")
