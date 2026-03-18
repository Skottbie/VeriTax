#!/usr/bin/env python3
"""Parse Pro sub-agent session JSONL to find tool calls."""
import sys, json

for i, line in enumerate(sys.stdin, 1):
    try:
        obj = json.loads(line)
        entry_type = obj.get("type", "?")
        if entry_type == "message":
            m = obj.get("message", {})
            role = m.get("role", "?")
            tc = m.get("tool_calls", [])
            if tc:
                for t in tc:
                    fn = t.get("function", t)
                    name = fn.get("name", t.get("name", "?"))
                    args = fn.get("arguments", t.get("arguments", {}))
                    if isinstance(args, str):
                        args_str = args[:400]
                    else:
                        args_str = json.dumps(args, ensure_ascii=False)[:400]
                    print(f"L{i}: {role} TOOL={name} args={args_str}")
            else:
                msg = m.get("content", "")
                if msg:
                    print(f"L{i}: {role}: {msg[:300]}")
                else:
                    print(f"L{i}: {role}: (empty)")
        elif entry_type == "session":
            sid = obj.get("id", "?")
            print(f"L{i}: SESSION id={sid}")
        elif entry_type == "model_change":
            model = obj.get("model", "?")
            print(f"L{i}: MODEL={model}")
        else:
            print(f"L{i}: TYPE={entry_type}")
    except Exception as e:
        print(f"L{i}: ERROR: {e}")
