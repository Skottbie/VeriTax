import sys, json
for l in sys.stdin:
    try:
        d = json.loads(l.strip())
        ts = d.get("time", "?")
        lv = d.get("_meta", {}).get("logLevelName", "?")
        msg = d.get("1", d.get("2", ""))
        if isinstance(msg, dict): msg = str(msg)
        print(f"[{ts}] {lv}: {msg[:200]}")
    except:
        print(l.strip()[:200])
