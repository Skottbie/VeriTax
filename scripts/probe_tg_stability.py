import json
import time
import urllib.request
from pathlib import Path

cfg = json.loads(Path('/home/skottbie/.openclaw/openclaw.json').read_text(encoding='utf-8'))
token = cfg['channels']['telegram']['botToken']
url = f'https://api.telegram.org/bot{token}/getMe'

ok = 0
fail = 0
for i in range(20):
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            if resp.status == 200:
                ok += 1
            else:
                fail += 1
                print(f'[{i}] status={resp.status}')
    except Exception as exc:
        fail += 1
        print(f'[{i}] err={type(exc).__name__}: {exc}')
    time.sleep(0.5)

print(f'OK={ok} FAIL={fail}')
