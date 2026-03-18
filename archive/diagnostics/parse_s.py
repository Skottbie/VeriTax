#!/usr/bin/env python3
"""Parse OpenClaw session JSONL — shows all tool calls and key events."""
import json, sys

path = sys.argv[1]
with open(path) as f:
    for i, line in enumerate(f, 1):
        obj = json.loads(line.strip())
        t = obj.get("type", "")
        msg = obj.get("message", {})
        role = msg.get("role", "")
        content = msg.get("content", [])
        if t in ("session", "model_change", "thinking_level_change", "custom"):
            if t == "session":
                print(f"L{i}: SESSION id={obj.get('id','')}")
            elif t == "model_change":
                print(f"L{i}: MODEL={obj.get('modelId','')}")
            continue
        if not isinstance(content, list):
            continue
        for c in content:
            if not isinstance(c, dict):
                continue
            ct = c.get("type", "")
            if ct == "toolCall":
                name = c.get("name", "")
                args = c.get("arguments", {})
                args_str = json.dumps(args, ensure_ascii=False)[:500]
                print(f"L{i}: CALL {name} → {args_str}")
            elif ct == "text":
                text = c.get("text", "")[:400]
                if role == "toolResult":
                    print(f"L{i}: RESULT: {text}")
                elif role == "assistant":
                    print(f"L{i}: ASST: {text}")
                elif role == "user":
                    print(f"L{i}: USER: {text}")
