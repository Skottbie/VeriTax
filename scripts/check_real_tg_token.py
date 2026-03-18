import json
import urllib.request
from pathlib import Path
cfg = json.loads(Path('/home/skottbie/.openclaw/openclaw.json').read_text(encoding='utf-8'))
token = cfg['channels']['telegram']['botToken']
url = f'https://api.telegram.org/bot{token}/getMe'
try:
    with urllib.request.urlopen(url, timeout=15) as response:
        print('status', response.status)
        print(response.read(200).decode('utf-8', 'ignore'))
except Exception as exc:
    print('error', repr(exc))
