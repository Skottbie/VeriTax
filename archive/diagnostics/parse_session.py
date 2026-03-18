#!/usr/bin/env python3
"""Parse OpenClaw session JSONL to extract tool calls and key events."""
import json, sys

path = sys.argv[1] if len(sys.argv) > 1 else "/home/skottbie/.openclaw/agents/main/sessions/0b0d6c3c-7ae5-46fd-bfd8-a5ffd50c6942.jsonl"

with open(path) as f:
    for i, line in enumerate(f, 1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        
        t = obj.get("type", "")
        msg = obj.get("message", {})
        role = msg.get("role", "")
        content = msg.get("content", "")
        
        # Print line summary
        if t == "session":
            print(f"L{i}: SESSION id={obj.get('id','')}")
        elif t == "model_change":
            print(f"L{i}: MODEL_CHANGE provider={obj.get('provider','')} model={obj.get('modelId','')}")
        elif t == "message":
            if role == "user":
                text = ""
                if isinstance(content, str):
                    text = content[:200]
                elif isinstance(content, list):
                    for c in content:
                        if isinstance(c, dict) and c.get("type") == "text":
                            text = c.get("text", "")[:200]
                            break
                print(f"L{i}: USER: {text}")
            elif role == "assistant":
                # Check for tool_use in content
                if isinstance(content, list):
                    for c in content:
                        if isinstance(c, dict):
                            if c.get("type") == "tool_use":
                                name = c.get("name", "")
                                inp = json.dumps(c.get("input", {}), ensure_ascii=False)[:300]
                                print(f"L{i}: TOOL_CALL: {name} input={inp}")
                            elif c.get("type") == "text":
                                text = c.get("text", "")[:300]
                                print(f"L{i}: ASSISTANT: {text}")
                elif isinstance(content, str):
                    print(f"L{i}: ASSISTANT: {content[:300]}")
            elif role == "tool":
                name = msg.get("name", "") or ""
                tool_content = ""
                if isinstance(content, list):
                    for c in content:
                        if isinstance(c, dict) and c.get("type") == "text":
                            tool_content = c.get("text", "")[:500]
                            break
                elif isinstance(content, str):
                    tool_content = content[:500]
                print(f"L{i}: TOOL_RESULT: {name} => {tool_content}")
        elif t == "summary":
            print(f"L{i}: SUMMARY: {str(obj.get('summary',''))[:200]}")
        else:
            print(f"L{i}: TYPE={t}")
