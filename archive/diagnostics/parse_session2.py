#!/usr/bin/env python3
"""Extract lines 8-26 details from session JSONL."""
import json

path = "/home/skottbie/.openclaw/agents/main/sessions/0b0d6c3c-7ae5-46fd-bfd8-a5ffd50c6942.jsonl"
with open(path) as f:
    for i, line in enumerate(f, 1):
        if i < 8 or i > 26:
            continue
        obj = json.loads(line.strip())
        t = obj.get("type", "")
        msg = obj.get("message", {})
        role = msg.get("role", "")
        content = msg.get("content", "")
        if isinstance(content, list):
            types_list = [c.get("type", "?") for c in content if isinstance(c, dict)]
            names_list = [c.get("name", "") for c in content if isinstance(c, dict) and c.get("type") == "tool_use"]
            inputs_list = []
            for c in content:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    inp = json.dumps(c.get("input", {}), ensure_ascii=False)[:400]
                    inputs_list.append(f"{c.get('name','')}({inp})")
            tool_results = []
            for c in content:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    tool_results.append(str(c.get("content", ""))[:300])
            print(f"L{i}: type={t} role={role} content_types={types_list}")
            if names_list:
                print(f"  TOOL_USE: {inputs_list}")
            if tool_results:
                print(f"  TOOL_RESULT: {tool_results}")
        elif isinstance(content, str):
            print(f"L{i}: type={t} role={role} text={content[:200]}")
        else:
            print(f"L{i}: type={t} role={role} keys={list(obj.keys())[:10]}")
